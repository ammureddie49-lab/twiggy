import asyncio,json,time,os,re,collections
from contextlib import asynccontextmanager
from fastapi import FastAPI,Request,HTTPException,Query
from fastapi.responses import JSONResponse,StreamingResponse,FileResponse
from fastapi.staticfiles import StaticFiles
from .config import ROOT,MODE,LLM_MODEL,PORT,PUBLIC_ORIGIN,COOKIE_SECURE,DB_BACKEND
from .db import init,authenticate,tx,canon,ident,now,digest
from . import auth,commerce
from .domain import DomainError
from .mcp_gateway import manager,MCPGateway,validated_call
from .agent import Genie,create_conversation,add_message,history
@asynccontextmanager
async def lifespan(app):
    init()
    async with manager.run():
        async def sim():
            while True:
                await asyncio.sleep(.5)
                try:await asyncio.to_thread(commerce.tick)
                except Exception:pass
        # Hosted DB mode advances on order reads/SSE, using persisted due
        # timestamps. No constant polling to keep free database compute awake.
        # Local mode keeps the periodic simulation worker as well.
        task=asyncio.create_task(sim()) if DB_BACKEND=="sqlite" else None
        try:yield
        finally:
            if task:
                task.cancel()
                await asyncio.gather(task,return_exceptions=True)
app=FastAPI(title="Twiggy Commerce & Genie",version="1.0.0",lifespan=lifespan)
app.add_middleware(MCPGateway)
# Simple bounded local limiter; for multi-instance production move this to shared ingress/store.
limits={}
@app.middleware("http")
async def policy(request,call_next):
    if request.url.path.startswith("/api/"):
        cl=request.headers.get("content-length")
        if cl and int(cl)>262144:return JSONResponse({"ok":False,"error":{"code":"INVALID_INPUT","message":"Request too large."}},413)
        if request.method not in ("GET","HEAD","OPTIONS") and request.cookies.get("twiggy_session"):
            origin=request.headers.get("origin")
            if origin and origin not in (PUBLIC_ORIGIN,f"http://127.0.0.1:{PORT}",f"http://localhost:{PORT}"):return JSONResponse({"ok":False,"error":{"code":"FORBIDDEN","message":"Origin not allowed."}},403)
        if request.url.path in ("/api/auth/login","/api/auth/signup","/api/eval/token","/api/chat"):
            ip=request.client.host if request.client else "unknown";k=(ip,request.url.path)
            nowx=time.monotonic();q=limits.setdefault(k,collections.deque())
            while q and q[0]<nowx-60:q.popleft()
            burst=120 if request.url.path in ("/api/eval/token","/api/chat") else 30
            if len(q)>=burst:return JSONResponse({"ok":False,"error":{"code":"RATE_LIMITED","message":"Please retry shortly."}},429)
            q.append(nowx)
            if len(limits)>3000:
                for a in list(limits)[:1000]:
                    if not limits[a] or limits[a][-1]<nowx-60:limits.pop(a,None)
    res=await call_next(request)
    res.headers["X-Content-Type-Options"]="nosniff"
    res.headers["Referrer-Policy"]="no-referrer"
    res.headers["X-Frame-Options"]="DENY"
    return res
@app.exception_handler(DomainError)
async def domain_error(req,e):return JSONResponse(commerce.error(e),status_code=401 if e.code=="AUTH_REQUIRED" else 422)
def get_raw(req):
    a=req.headers.get("authorization","")
    return a[7:] if a.lower().startswith("bearer ") else req.cookies.get("twiggy_session")
def who(req):
    raw=get_raw(req);user=authenticate(raw)
    if not user:raise HTTPException(401,"Authentication required.")
    return user,raw
def session_response(raw):
    res=JSONResponse({"ok":True})
    res.set_cookie("twiggy_session",raw,httponly=True,secure=COOKIE_SECURE,samesite="lax",max_age=86400,path="/")
    return res
@app.get("/ready")
def ready():return {"status":"ready"}
@app.get("/health")
def health():
    with tx() as c:
        n=c.execute("SELECT count(*) FROM restaurants").fetchone()[0]
        nd=c.execute("SELECT count(*) FROM dishes").fetchone()[0]
    return {"status":"ok","catalogue_restaurants":n,"catalogue_dishes":nd,"agent_mode":MODE,"database":DB_BACKEND}
@app.get("/api/config")
def conf():return {"mode":MODE,"model":LLM_MODEL if MODE=="llm" else None,"simulation":True,"cities":["Bengaluru","Mumbai","Delhi","Hyderabad","Chennai","Pune"]}
@app.post("/api/eval/token")
def eval_token(a:dict):return {"token":auth.create(a,True)}
@app.post("/api/auth/signup")
def signup(a:dict):return session_response(auth.create(a))
@app.post("/api/auth/login")
def login(a:dict):return session_response(auth.login(a))
@app.post("/api/auth/logout")
def logout(req:Request):
    raw=get_raw(req)
    if raw:auth.revoke(raw)
    r=JSONResponse({"ok":True});r.delete_cookie("twiggy_session");return r
@app.get("/api/profile")
def get_profile(req:Request):return commerce.ok(auth.public_profile(who(req)[0]))
@app.patch("/api/profile")
def profile_update(req:Request,a:dict):return commerce.ok(auth.change_profile(who(req)[0],a))
@app.get("/api/cart")
def cart(req:Request):return api_tool(req,"view_cart",{})
def api_tool(req,name,a):
    user,_=who(req);r=validated_call(user,name,a)
    if r["ok"]:return r
    code=r["error"]["code"]
    status=404 if code=="NOT_FOUND" else 409 if code in ("STALE_CART","CART_CONFLICT","CONFIRMATION_STALE","IDEMPOTENCY_CONFLICT") else 422
    return JSONResponse(r,status_code=status)
@app.get("/api/restaurants")
def restaurants(req:Request,query:str|None=None,restaurant_name:str|None=None,cuisine:str|None=None,city:str|None=None,diet:str|None=None,veg_only:bool|None=None,jain_friendly:bool|None=None,exclude_allergens:list[str]|None=Query(None),min_spice_level:int|None=None,max_spice_level:int|None=None,max_price:float|None=None,max_total:float|None=None,quantity:int|None=None,min_rating:float|None=None,max_eta_minutes:int|None=None,limit:int|None=None,cursor:str|None=None):
    args={k:v for k,v in locals().items() if k!="req" and v is not None}
    return api_tool(req,"search_restaurants",args)
@app.get("/api/restaurants/{rid}/menu")
def menu(req:Request,rid:str,query:str|None=None,eligible_only:bool|None=None):
    return api_tool(req,"get_menu",{"restaurant_id":rid}|{k:v for k,v in {"query":query,"eligible_only":eligible_only}.items() if v is not None})
@app.post("/api/cart/items")
def add(req:Request,a:dict):return api_tool(req,"add_to_cart",a)
@app.patch("/api/cart/items/{did}")
def update(req:Request,did:str,a:dict):return api_tool(req,"update_cart_item",a|{"dish_id":did})
@app.delete("/api/cart/items/{did}")
def remove(req:Request,did:str,expected_revision:int|None=None):return api_tool(req,"remove_from_cart",{"dish_id":did}|({"expected_revision":expected_revision} if expected_revision is not None else {}))
@app.post("/api/cart/replace")
def replace(req:Request,a:dict):return api_tool(req,"replace_cart_item",a)
@app.post("/api/cart/approve-budget")
def approve(req:Request,a:dict):return api_tool(req,"approve_budget_override",a)
@app.post("/api/orders/preview")
def preview(req:Request,a:dict):return api_tool(req,"preview_order",a)
@app.post("/api/orders")
def place(req:Request,a:dict):return api_tool(req,"place_order",a)
@app.get("/api/orders")
def orders(req:Request):return api_tool(req,"list_orders",{})
@app.get("/api/orders/{oid}")
def order(req:Request,oid:str):return api_tool(req,"track_order",{"order_id":oid})
@app.post("/api/orders/{oid}/cancel")
def cancel(req:Request,oid:str):return api_tool(req,"cancel_order",{"order_id":oid})
def sse(event,data):return "event: "+event+"\ndata: "+json.dumps(data,ensure_ascii=False,separators=(",",":"))+"\n\n"
@app.get("/api/orders/{oid}/events")
async def order_events(req:Request,oid:str):
    user,_=who(req)
    first=await asyncio.to_thread(commerce.call,user,"track_order",{"order_id":oid})
    if not first["ok"]:raise HTTPException(404,"Order not found")
    async def stream():
        prev=None
        while not await req.is_disconnected():
            r=await asyncio.to_thread(commerce.call,user,"track_order",{"order_id":oid})
            if not r["ok"]:break
            o=r["data"]
            if o["status"]!=prev:
                yield sse("order.status",o);prev=o["status"]
            if prev in ("DELIVERED","CANCELLED"):break
            yield ": heartbeat\n\n"
            await asyncio.sleep(1)
    return StreamingResponse(stream(),media_type="text/event-stream",headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})
@app.post("/api/conversations")
def new_conversation(req:Request):
    user,_=who(req);cid,_=create_conversation(user);return {"conversation_id":cid}
@app.get("/api/conversations/{cid}")
def get_conversation(req:Request,cid:str):
    user,_=who(req)
    if not re.fullmatch(r"[A-Za-z0-9_-]{24}",cid):raise HTTPException(422,"Invalid conversation ID.")
    try:_,state=create_conversation(user,cid)
    except ValueError:raise HTTPException(404,"Conversation not found")
    return {"conversation_id":cid,"messages":history(user,cid),"pending":{k:v for k,v in state.get("pending",{}).items() if k!="handle"}}
@app.post("/api/chat")
async def chat(req:Request,a:dict):
    user,raw=who(req)
    text=a.get("text","");action=a.get("action")
    if not isinstance(text,str) or len(text)>2500 or (not text.strip() and action!="confirm"):raise HTTPException(422,"Provide a valid message.")
    if action not in (None,"confirm"):raise HTTPException(422,"Invalid action.")
    cid=a.get("conversation_id")
    if cid is not None and (not isinstance(cid,str) or not re.fullmatch(r"[A-Za-z0-9_-]{24}",cid)):
        raise HTTPException(422,"Invalid conversation ID.")
    try:cid,state=create_conversation(user,a.get("conversation_id"))
    except ValueError:raise HTTPException(404,"Conversation not found")
    tid=a.get("turn_id") or ident()
    if not isinstance(tid,str) or len(tid)>128:raise HTTPException(422,"Invalid turn ID.")
    with tx(True) as c:
        ph=digest(canon({"text":text,"review_ref":a.get("review_ref"),"action":action}))
        old=c.execute("SELECT * FROM chat_turns WHERE conversation_id=? AND turn_id=?",(cid,tid)).fetchone()
        if old and old["payload_hash"] and old["payload_hash"]!=ph:raise HTTPException(409,"Turn ID was already used with different input.")
        if old and old["status"]=="complete":
            async def replay():
                for e in json.loads(old["events"]):yield sse(e["type"],e["data"])
            return StreamingResponse(replay(),media_type="text/event-stream")
        if c.execute("SELECT 1 FROM chat_turns WHERE conversation_id=? AND status='running'",(cid,)).fetchone():raise HTTPException(409,"Another conversation turn is still running.")
        if old:c.execute("DELETE FROM chat_turns WHERE conversation_id=? AND turn_id=?",(cid,tid))
        c.execute("INSERT INTO chat_turns(conversation_id,turn_id,status,payload_hash) VALUES(?,?,?,?)",(cid,tid,"running",ph))
    q=asyncio.Queue();events=[]
    async def emit(kind,data):
        e={"type":kind,"data":dict(data)|{"seq":len(events)+1}}
        events.append(e);await q.put(e)
    async def run():
        g=Genie(user,raw,cid,state,emit,tid);started=time.monotonic()
        try:
            add_message(cid,"user",text or "Confirm")
            await emit("turn.started",{"conversation_id":cid,"turn_id":tid,"mode":MODE})
            await asyncio.wait_for(g.run(text,a.get("review_ref"),action),timeout=150)
            add_message(cid,"assistant",g.reply)
        except Exception as ex:
            # deliberately no stack traces or secrets in client responses
            await emit("assistant.delta",{"text":"Something went wrong while connecting to the ordering service. Check your cart or orders before retrying."})
            await emit("turn.failed",{"code":"SERVICE_UNAVAILABLE"})
        finally:
            await emit("assistant.completed",{"tool_calls":g.calls,"latency_ms":round((time.monotonic()-started)*1000),"usage":g.usage,"provider":g.provider,"mode":MODE})
            with tx(True) as c:c.execute("UPDATE chat_turns SET status='complete',events=? WHERE conversation_id=? AND turn_id=?",(canon(events),cid,tid))
            await q.put(None)
    task=asyncio.create_task(run())
    async def stream():
        while True:
            e=await q.get()
            if e is None:break
            yield sse(e["type"],e["data"])
    return StreamingResponse(stream(),media_type="text/event-stream",headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})
app.mount("/static",StaticFiles(directory=ROOT/"twiggy/static"),name="static")
@app.get("/")
def index():return FileResponse(ROOT/"twiggy/static/index.html")
