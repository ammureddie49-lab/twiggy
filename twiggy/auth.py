import hashlib,secrets,hmac,re,json,math
from .db import tx,ident,issue,now,canon,new_cart,digest,active_cart
from .domain import *
from .commerce import invalidate,profile
def hash_password(pw):
    salt=secrets.token_hex(16)
    dk=hashlib.scrypt(pw.encode(),salt=bytes.fromhex(salt),n=2**14,r=8,p=1,dklen=32)
    return salt+":"+dk.hex()
def verify(pw,v):
    if not v:return False
    try:
        s,h=v.split(":");return hmac.compare_digest(hashlib.scrypt(pw.encode(),salt=bytes.fromhex(s),n=2**14,r=8,p=1,dklen=32).hex(),h)
    except Exception:return False
def validate_profile(a):
    diet=a.get("diet","veg")
    if diet not in DIETS:fail("INVALID_INPUT","Invalid diet.")
    city=normalize_city(a.get("city",""))
    raw_xs=a.get("allergens",[])
    if not isinstance(raw_xs,list) or any(not isinstance(x,str) or not x.strip() or len(x)>64 for x in raw_xs):fail("INVALID_INPUT","Allergens must be nonempty strings.")
    xs=allergens(raw_xs);budget=paise(a.get("budget",500))
    if budget<=0:fail("INVALID_INPUT","Budget must be positive.")
    address=a.get("address")
    if address is not None and (not isinstance(address,str) or len(address)>250):fail("INVALID_INPUT","Invalid address.")
    lat,lng=a.get("lat"),a.get("lng")
    if (lat is None)!=(lng is None):fail("INVALID_INPUT","Both coordinates required.")
    if lat is not None and (not isinstance(lat,(int,float)) or not isinstance(lng,(int,float)) or not math.isfinite(lat) or not math.isfinite(lng) or abs(lat)>90 or abs(lng)>180):fail("INVALID_INPUT","Invalid coordinates.")
    # prevent impossible same-city ETA from arbitrary far-away location
    if lat is not None:
        anchor=CONFIG["evalCityAnchors"][city]
        if abs(lat-anchor["lat"])>.8 or abs(lng-anchor["lng"])>.8:fail("INVALID_INPUT","Coordinates must be within the selected delivery city.")
    return diet,city,xs,budget,address,lat,lng
def create(a,eval_user=False):
    diet,city,xs,budget,address,lat,lng=validate_profile(a)
    email=None;pw=None
    if not eval_user:
        email=str(a.get("email","")).strip().lower();pw=a.get("password","")
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email) or len(email)>254 or not isinstance(pw,str) or not 8<=len(pw)<=128:fail("INVALID_INPUT","Valid email and password (8–128 characters) required.")
        pw=hash_password(pw)
    with tx(True) as c:
        if email and c.execute("SELECT 1 FROM users WHERE email=?",(email,)).fetchone():fail("INVALID_INPUT","Account could not be created.")
        uid=ident();c.execute("INSERT INTO users VALUES(?,?,?,?,?)",(uid,email,pw,int(eval_user),now()))
        c.execute("INSERT INTO profiles(user_id,city,address,lat,lng,diet,allergens,budget) VALUES(?,?,?,?,?,?,?,?)",(uid,city,address,lat,lng,diet,canon(xs),budget))
        new_cart(c,uid);return issue(c,uid)
def login(a):
    email=str(a.get("email","")).strip().lower();pw=a.get("password","")
    if not isinstance(pw,str) or len(pw)>128:fail("AUTH_REQUIRED","Invalid credentials.")
    with tx(True) as c:
        r=c.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
        if not r or not verify(pw,r["password_hash"]):fail("AUTH_REQUIRED","Invalid credentials.")
        return issue(c,r["id"])
def public_profile(user):
    with tx() as c:
        p=profile(c,user);u=c.execute("SELECT email,is_eval FROM users WHERE id=?",(user,)).fetchone()
        return {"email":u["email"],"is_eval":bool(u["is_eval"]),"city":p["city"],"diet":p["diet"],"allergens":p["allergens"],"budget":rupees(p["budget"]),"address":p["address"],"lat":p["lat"],"lng":p["lng"],"revision":p["revision"],"location_kind":"actual" if p["lat"] is not None else "simulated"}
def change_profile(user,a):
    with tx(True) as c:
        p=profile(c,user);base={k:p[k] for k in ("city","diet","allergens","address","lat","lng")}|{"budget":rupees(p["budget"])}
        if "city" in a and normalize_city(a["city"])!=p["city"]:
            base["lat"]=base["lng"]=None
        diet,city,xs,budget,address,lat,lng=validate_profile(base|a)
        c.execute("UPDATE profiles SET diet=?,city=?,allergens=?,budget=?,address=?,lat=?,lng=?,revision=revision+1 WHERE user_id=?",(diet,city,canon(xs),budget,address,lat,lng,user))
        cart=active_cart(c,user);invalidate(c,cart);c.execute("UPDATE carts SET revision=revision+1,override_cap=NULL,override_hash=NULL WHERE id=?",(cart["id"],))
    return public_profile(user)
def revoke(raw):
    with tx(True) as c:c.execute("UPDATE tokens SET revoked=1 WHERE hash=?",(digest(raw),))
