import sqlite3,json,time,hashlib,secrets,os,re
from collections.abc import Mapping
from contextlib import contextmanager
from pathlib import Path
from .config import ROOT,DB_PATH,CONFIG,DATABASE_URL,DB_BACKEND
SCHEMA="""
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,email TEXT UNIQUE,password_hash TEXT,is_eval INTEGER NOT NULL,created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS profiles(user_id TEXT PRIMARY KEY REFERENCES users(id),city TEXT NOT NULL,address TEXT,lat REAL,lng REAL,diet TEXT NOT NULL,allergens TEXT NOT NULL,budget INTEGER NOT NULL CHECK(budget>0),revision INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS tokens(hash TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id),expires REAL NOT NULL,revoked INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS restaurants(id TEXT PRIMARY KEY,name TEXT NOT NULL,city TEXT NOT NULL,cuisine TEXT NOT NULL,description TEXT NOT NULL,lat REAL NOT NULL,lng REAL NOT NULL,rating REAL NOT NULL,open_hours TEXT NOT NULL,is_open INTEGER NOT NULL,price_band INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS dishes(id TEXT PRIMARY KEY,restaurant_id TEXT NOT NULL REFERENCES restaurants(id),name TEXT NOT NULL,veg_type TEXT NOT NULL,jain_friendly INTEGER NOT NULL,spice_level INTEGER NOT NULL CHECK(spice_level BETWEEN 0 AND 5),allergens TEXT NOT NULL,price INTEGER NOT NULL CHECK(price>0),prep_minutes INTEGER NOT NULL,rating REAL NOT NULL);
CREATE INDEX IF NOT EXISTS ix_rest_city ON restaurants(city,is_open,cuisine);
CREATE INDEX IF NOT EXISTS ix_dish_rest ON dishes(restaurant_id);
CREATE TABLE IF NOT EXISTS carts(id TEXT PRIMARY KEY,owner TEXT NOT NULL REFERENCES users(id),revision INTEGER NOT NULL DEFAULT 0,active INTEGER NOT NULL DEFAULT 1,constraints TEXT NOT NULL DEFAULT '{}',override_cap INTEGER,override_hash TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS uq_active_cart ON carts(owner) WHERE active=1;
CREATE TABLE IF NOT EXISTS cart_items(cart_id TEXT NOT NULL REFERENCES carts(id),dish_id TEXT NOT NULL REFERENCES dishes(id),qty INTEGER NOT NULL CHECK(qty BETWEEN 1 AND 50),PRIMARY KEY(cart_id,dish_id));
CREATE TABLE IF NOT EXISTS challenges(hash TEXT PRIMARY KEY,owner TEXT NOT NULL REFERENCES users(id),cart_id TEXT NOT NULL REFERENCES carts(id),revision INTEGER NOT NULL,profile_revision INTEGER NOT NULL,kind TEXT NOT NULL,proposal TEXT NOT NULL,expires REAL NOT NULL,consumed INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS confirmations(hash TEXT PRIMARY KEY,owner TEXT NOT NULL REFERENCES users(id),cart_id TEXT NOT NULL REFERENCES carts(id),revision INTEGER NOT NULL,profile_revision INTEGER NOT NULL,quote TEXT NOT NULL,expires REAL NOT NULL,consumed INTEGER NOT NULL DEFAULT 0,revoked INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY,owner TEXT NOT NULL REFERENCES users(id),confirmation_hash TEXT NOT NULL UNIQUE REFERENCES confirmations(hash),quote TEXT NOT NULL,status TEXT NOT NULL,created REAL NOT NULL,next_at REAL);
CREATE INDEX IF NOT EXISTS ix_orders_owner ON orders(owner,created);
CREATE INDEX IF NOT EXISTS ix_orders_due ON orders(status,next_at);
CREATE TABLE IF NOT EXISTS order_events(order_id TEXT NOT NULL REFERENCES orders(id),seq INTEGER NOT NULL,status TEXT NOT NULL,occurred REAL NOT NULL,PRIMARY KEY(order_id,seq),UNIQUE(order_id,status));
CREATE TABLE IF NOT EXISTS idempotency(owner TEXT NOT NULL,op TEXT NOT NULL,request_id TEXT NOT NULL,payload_hash TEXT NOT NULL,result TEXT NOT NULL,PRIMARY KEY(owner,op,request_id));
CREATE TABLE IF NOT EXISTS conversations(id TEXT PRIMARY KEY,owner TEXT NOT NULL REFERENCES users(id),state TEXT NOT NULL DEFAULT '{}',revision INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT,conversation_id TEXT NOT NULL REFERENCES conversations(id),role TEXT NOT NULL,content TEXT NOT NULL,created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS chat_turns(conversation_id TEXT NOT NULL,turn_id TEXT NOT NULL,status TEXT NOT NULL,events TEXT,payload_hash TEXT,PRIMARY KEY(conversation_id,turn_id));
"""
def now():return time.time()
def ident():return secrets.token_urlsafe(18)
def token():return secrets.token_urlsafe(32)
def digest(x):return hashlib.sha256(x.encode()).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False)
class PgRow(Mapping):
    """SQLite-row-compatible named and integer indexing for psycopg."""
    def __init__(self,columns,values):self.columns=columns;self.values=values
    def __getitem__(self,key):
        if isinstance(key,int):return self.values[key]
        try:return self.values[self.columns.index(key)]
        except ValueError:raise KeyError(key)
    def __iter__(self):return iter(self.columns)
    def __len__(self):return len(self.columns)
def pg_row_factory(cursor):
    columns=tuple(col.name for col in cursor.description or ())
    return lambda values:PgRow(columns,values)
def pg_sql(sql):
    # All application SQL is static and uses qmark placeholders; values are
    # still driver-bound, never interpolated. No dynamic SQL from the model.
    if sql.lstrip().upper().startswith("INSERT OR IGNORE INTO "):
        sql=re.sub(r"INSERT OR IGNORE INTO ","INSERT INTO ",sql,count=1,flags=re.I)+" ON CONFLICT DO NOTHING"
    return sql.replace("?","%s")
class PgConnection:
    def __init__(self):
        import psycopg
        self.raw=psycopg.connect(DATABASE_URL,connect_timeout=10,autocommit=True,row_factory=pg_row_factory,prepare_threshold=None)
    def execute(self,sql,args=()):return self.raw.execute(pg_sql(sql),args)
    def executemany(self,sql,args):
        with self.raw.cursor() as cur:cur.executemany(pg_sql(sql),args)
    def commit(self):self.raw.execute("COMMIT")
    def rollback(self):self.raw.execute("ROLLBACK")
    def close(self):self.raw.close()
def connect():
    if DB_BACKEND=="postgresql":return PgConnection()
    p=Path(DB_PATH);p.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(DB_PATH,timeout=15,isolation_level=None);c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON");c.execute("PRAGMA busy_timeout=15000")
    return c
def begin(c,write=False):
    if DB_BACKEND=="postgresql":
        c.execute("BEGIN")
        # Same single-writer semantics as SQLite BEGIN IMMEDIATE, including
        # multiple processes. Transaction-scoped, automatically released.
        if write:c.execute("SELECT pg_advisory_xact_lock(761204351)")
    else:c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
@contextmanager
def tx(write=False):
    c=connect()
    try:
        begin(c,write)
        yield c;c.commit()
    except BaseException:
        c.rollback();raise
    finally:c.close()
def init():
    c=connect()
    try:
        if DB_BACKEND=="postgresql":
            begin(c,True)
            schema=SCHEMA.replace("PRAGMA foreign_keys=ON;","").replace("INTEGER PRIMARY KEY AUTOINCREMENT","BIGSERIAL PRIMARY KEY")
            schema=re.sub(r"\bREAL\b","DOUBLE PRECISION",schema)
            for statement in schema.split(";"):
                if statement.strip():c.execute(statement)
            c.execute("ALTER TABLE chat_turns ADD COLUMN IF NOT EXISTS payload_hash TEXT")
        else:
            c.execute("PRAGMA journal_mode=WAL");c.executescript(SCHEMA)
            if "payload_hash" not in {r[1] for r in c.execute("PRAGMA table_info(chat_turns)")}:c.execute("ALTER TABLE chat_turns ADD COLUMN payload_hash TEXT")
            begin(c,True)
        # Single-instance baseline recovery after an interrupted process.
        c.execute("UPDATE chat_turns SET status='abandoned' WHERE status='running'")
        rs=json.loads((ROOT/"data/twiggy_genie_v1/restaurants.json").read_text(encoding="utf-8"));ds=json.loads((ROOT/"data/twiggy_genie_v1/dishes.json").read_text(encoding="utf-8"))
        assert len(rs)==120 and len(ds)==3000
        # Preserve runtime availability changes; initial seed is idempotent.
        if c.execute("SELECT count(*) FROM restaurants").fetchone()[0]!=120:
            c.executemany("INSERT OR IGNORE INTO restaurants VALUES(?,?,?,?,?,?,?,?,?,?,?)",[(r["id"],r["name"],r["city"],r["cuisine"],r["description"],r["lat"],r["lng"],r["rating"],r["open_hours"],int(r["is_open"]),r["price_band"]) for r in rs])
        if c.execute("SELECT count(*) FROM dishes").fetchone()[0]!=3000:
            c.executemany("INSERT OR IGNORE INTO dishes VALUES(?,?,?,?,?,?,?,?,?,?)",[(d["id"],d["restaurant_id"],d["name"],d["veg_type"],int(d["jain_friendly"]),d["spice_level"],canon(d["allergens"]),d["price"]*100,d["prep_minutes"],d["rating"]) for d in ds])
        if c.execute("SELECT count(*) FROM restaurants").fetchone()[0]!=120 or c.execute("SELECT count(*) FROM dishes").fetchone()[0]!=3000:
            raise RuntimeError("Catalogue count differs from the official seed")
        c.commit()
    except BaseException:
        c.rollback();raise
    finally:c.close()
def new_cart(c,owner):
    cid=ident();c.execute("INSERT INTO carts(id,owner) VALUES(?,?)",(cid,owner));return c.execute("SELECT * FROM carts WHERE id=?",(cid,)).fetchone()
def active_cart(c,owner):
    row=c.execute("SELECT * FROM carts WHERE owner=? AND active=1",(owner,)).fetchone()
    if not row:return new_cart(c,owner)
    return row
def issue(c,owner,ttl=86400):
    raw=token();c.execute("INSERT INTO tokens(hash,user_id,expires) VALUES(?,?,?)",(digest(raw),owner,now()+ttl));return raw
def authenticate(raw):
    if not raw or len(raw)>256:return None
    with tx() as c:
        r=c.execute("SELECT user_id FROM tokens WHERE hash=? AND expires>? AND revoked=0",(digest(raw),now())).fetchone()
        return r["user_id"] if r else None
