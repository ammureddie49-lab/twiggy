import json,time,math,hashlib,secrets
from datetime import datetime,timezone
from .db import tx,active_cart,new_cart,issue,ident,token,digest,canon,now
from .domain import *
from .config import CONFIG,SIM_SPEED
def iso(t):return datetime.fromtimestamp(t,timezone.utc).isoformat().replace("+00:00","Z")
def ok(data):return {"ok":True,"data":data}
def error(e):return {"ok":False,"error":{"code":e.code,"message":e.message}}
def profile(c,user):
    row=c.execute("SELECT * FROM profiles WHERE user_id=?",(user,)).fetchone()
    if not row:fail("AUTH_REQUIRED","Authentication required.")
    return profile_from(row)
def rest(c,id):
    r=c.execute("SELECT * FROM restaurants WHERE id=?",(id,)).fetchone()
    if not r:fail("NOT_FOUND","Restaurant not found.")
    return dict(r)
def dish(c,id):
    d=c.execute("SELECT * FROM dishes WHERE id=?",(id,)).fetchone()
    if not d:fail("NOT_FOUND","Dish not found.")
    return dict(d)
def lines(c,cart):return {r["dish_id"]:r["qty"] for r in c.execute("SELECT * FROM cart_items WHERE cart_id=? ORDER BY dish_id",(cart["id"],))}
def bound(cart,p):return cart["override_cap"] if cart["override_hash"] and cart["override_cap"] else None
def check_revision(cart,a):
    if a.get("expected_revision") is not None and a["expected_revision"]!=cart["revision"]:fail("STALE_CART","Your cart changed; refresh and review.")
def invalidate(c,cart):
    c.execute("UPDATE confirmations SET revoked=1 WHERE cart_id=? AND consumed=0",(cart["id"],))
    c.execute("UPDATE challenges SET consumed=1 WHERE cart_id=? AND consumed=0",(cart["id"],))
def build_cart(c,p,cart,items,co,validate=False,preview=False):
    if len(items)>CONFIG["maxCartLines"]:fail("INVALID_INPUT","Too many cart items.")
    ds=[];r=None;subtotal=0;et=0;warnings=[]
    for did,q in sorted(items.items()):
        if not isinstance(q,int) or isinstance(q,bool) or not(1<=q<=CONFIG["maxQuantityPerDish"]):fail("INVALID_INPUT","Quantity must be 1–50.")
        d=dish(c,did);rr=rest(c,d["restaurant_id"])
        if r and r["id"]!=rr["id"]:fail("CART_CONFLICT","One restaurant per cart. Remove existing items or replace a single item.")
        r=rr;bad=reasons(p,co,rr,d);warnings+=bad
        if validate and bad:fail(bad[0],MESSAGES[bad[0]])
        et=max(et,eta(p,rr,d));subtotal+=d["price"]*q
        ds.append({"dish_id":did,"name":d["name"],"quantity":q,"unit_price":rupees(d["price"]),"line_total":rupees(d["price"]*q),"declared_allergens":json.loads(d["allergens"]),"veg_type":d["veg_type"],"jain_friendly":bool(d["jain_friendly"]),"spice_level":d["spice_level"]})
    fee=CONFIG["feePaise"] if items else 0
    total=subtotal+fee
    if total>paise(co["max_total"]):warnings.append("BUDGET_EXCEEDED")
    return {"cart_id":cart["id"],"revision":cart["revision"],"restaurant":restaurant_dto(r) if r else None,"items":ds,"subtotal":rupees(subtotal),"delivery_fee":rupees(fee),"total":rupees(total),"currency":"INR","eta_minutes":et if items else None,"constraints":co,"eligible_for_preview":bool(items) and not warnings,"warnings":sorted(set(warnings))}
def cart_dto(c,p,cart):
    return build_cart(c,p,cart,lines(c,cart),constraints(p,json.loads(cart["constraints"]),override=bound(cart,p)))
def bind_chat_constraints(user,changes,replace_budget=False):
    """Commit safety changes independently of a later failed mutation/preview."""
    with tx(True) as c:
        cart=active_cart(c,user);p=profile(c,user)
        current=json.loads(cart["constraints"])
        # An empty cart has no items to revalidate. Revoke any unaccepted proposal.
        if not lines(c,cart):
            invalidate(c,cart)
            return cart_dto(c,p,cart)
        if replace_budget:current.pop("max_total",None)
        co=constraints(p,current,changes,override=None if replace_budget else bound(cart,p))
        if replace_budget or co!=json.loads(cart["constraints"]):
            invalidate(c,cart)
            if replace_budget:
                c.execute("UPDATE carts SET override_hash=NULL,override_cap=NULL WHERE id=?",(cart["id"],))
            c.execute("UPDATE carts SET constraints=?,revision=revision+1 WHERE id=?",(canon(co),cart["id"]))
        return cart_dto(c,p,active_cart(c,user))

def update_cart(c,cart,items,co,override=None):
    invalidate(c,cart);c.execute("DELETE FROM cart_items WHERE cart_id=?",(cart["id"],))
    c.executemany("INSERT INTO cart_items VALUES(?,?,?)",[(cart["id"],did,q) for did,q in items.items()])
    c.execute("UPDATE carts SET revision=revision+1,constraints=?,override_cap=?,override_hash=? WHERE id=?",(canon(co) if items else "{}",override,digest(canon(items)) if override is not None else None,cart["id"]))
    return c.execute("SELECT * FROM carts WHERE id=?",(cart["id"],)).fetchone()
def idem_get(c,user,op,a):
    rid=a.get("request_id")
    if not rid:return None
    row=c.execute("SELECT * FROM idempotency WHERE owner=? AND op=? AND request_id=?",(user,op,rid)).fetchone()
    if row:
        if row["payload_hash"]!=digest(canon(a)):fail("IDEMPOTENCY_CONFLICT","Request ID was used for different arguments.")
        return json.loads(row["result"])
def idem_put(c,user,op,a,res):
    if a.get("request_id"):c.execute("INSERT INTO idempotency VALUES(?,?,?,?,?)",(user,op,a["request_id"],digest(canon(a)),canon(res)))
def new_challenge(c,user,p,cart,kind,proposal):
    raw=token();ex=now()+CONFIG["challengeTTLSeconds"]
    c.execute("INSERT INTO challenges(hash,owner,cart_id,revision,profile_revision,kind,proposal,expires) VALUES(?,?,?,?,?,?,?,?)",(digest(raw),user,cart["id"],cart["revision"],p["revision"],kind,canon(proposal),ex))
    return raw,iso(ex)
def challenge(c,user,p,cart,raw,kind):
    row=c.execute("SELECT * FROM challenges WHERE hash=? AND owner=?",(digest(raw),user)).fetchone()
    if not row or row["kind"]!=kind:fail("CONFIRMATION_REQUIRED","Invalid approval challenge.")
    if row["expires"]<=now():fail("CONFIRMATION_EXPIRED","Approval challenge expired.")
    if row["consumed"] or row["cart_id"]!=cart["id"] or row["revision"]!=cart["revision"] or row["profile_revision"]!=p["revision"]:fail("CONFIRMATION_STALE","Approval no longer matches the cart.")
    return row,json.loads(row["proposal"])
def search(user,a):
    with tx() as c:
        p=profile(c,user)
        if a.get("city") and a["city"]!=p["city"]:fail("CITY_MISMATCH","Search is restricted to your delivery city.")
        z=dict(a)
        # Multiple dietary filters are intersections, never overrides that
        # silently weaken a stricter explicit request.
        requested=[x for x in (a.get("diet"),"veg" if a.get("veg_only") else None,"jain" if a.get("jain_friendly") else None) if x is not None]
        if requested:z["diet"]=min(requested,key=lambda x:DIETS[x])
        co=constraints(p,None,z)
        qty=a.get("quantity",1);results=[]
        # Bulk query instead of per-restaurant DB round trips; particularly
        # important for remote hosted PostgreSQL.
        dish_groups={}
        for dr in c.execute("SELECT d.* FROM dishes d JOIN restaurants r ON r.id=d.restaurant_id WHERE r.city=? AND r.is_open=1",(p["city"],)):
            dish_groups.setdefault(dr["restaurant_id"],[]).append(dr)
        dish_hit=bool(a.get("query")) and any(match(a["query"],d["name"]) for group in dish_groups.values() for d in group)
        for rr in c.execute("SELECT * FROM restaurants WHERE city=? AND is_open=1",(p["city"],)):
            r=dict(rr)
            if a.get("restaurant_name") and not match(a["restaurant_name"],r["name"]) and a["restaurant_name"]!=r["id"]:continue
            if a.get("cuisine") and not match(a["cuisine"],r["cuisine"]):continue
            if a.get("min_rating") is not None and r["rating"]<a["min_rating"]:continue
            ds=[]
            for dr in dish_groups.get(r["id"],[]):
                d=dict(dr)
                if a.get("query") and not (match(a["query"],d["name"]) or (not dish_hit and (match(a["query"],r["name"]) or match(a["query"],r["cuisine"]))) or a["query"] in (r["id"],d["id"])):continue
                if a.get("max_price") is not None and d["price"]>paise(a["max_price"]):continue
                dto=dish_dto(p,co,r,d,qty)
                if dto["eligible"]:ds.append(dto)
            if ds:
                ds.sort(key=lambda d:(-d["rating"],d["eta_minutes"],d["estimated_total"],d["id"]))
                results.append({"restaurant":restaurant_dto(r),"matching_dishes":ds})
        results.sort(key=lambda x:(-max(d["rating"] for d in x["matching_dishes"]),min(d["eta_minutes"] for d in x["matching_dishes"]),-x["restaurant"]["rating"],x["restaurant"]["id"]))
        try:off=int(a.get("cursor","0"));assert 0<=off<=120
        except Exception:fail("INVALID_INPUT","Invalid search cursor.")
        lim=a.get("limit",10);page=results[off:off+lim]
        return {"restaurants":page,"next_cursor":str(off+lim) if off+lim<len(results) else None,"applied_constraints":co,"no_match_reason":None if page else "No catalogue match satisfies all selected constraints."}
def menu(user,a):
    with tx() as c:
        p=profile(c,user);r=rest(c,a["restaurant_id"]);co=constraints(p)
        ds=[dish_dto(p,co,r,dict(d)) for d in c.execute("SELECT * FROM dishes WHERE restaurant_id=? ORDER BY id",(r["id"],)) if match(a.get("query"),d["name"])]
        if a.get("eligible_only"):ds=[d for d in ds if d["eligible"]]
        return {"restaurant":restaurant_dto(r),"dishes":ds}
def view(user,a):
    with tx(True) as c:return cart_dto(c,profile(c,user),active_cart(c,user))
def mutate(user,a,op):
    with tx(True) as c:
        prior=idem_get(c,user,op,a)
        if prior is not None:return prior
        p=profile(c,user);cart=active_cart(c,user);check_revision(cart,a)
        items=lines(c,cart);old=dict(items)
        if op=="add_to_cart":
            did=a["dish_id"];d=dish(c,did)
            if a.get("restaurant_id") and a["restaurant_id"]!=d["restaurant_id"]:fail("INVALID_INPUT","Dish is not from that restaurant.")
            items[did]=items.get(did,0)+a.get("quantity",1)
        elif op=="update_cart_item":
            if a["dish_id"] not in items:fail("NOT_FOUND","Item is not in your cart.")
            items[a["dish_id"]]=a["quantity"]
        elif op=="remove_from_cart":
            if a["dish_id"] not in items:fail("NOT_FOUND","Item is not in your cart.")
            del items[a["dish_id"]]
        elif op=="replace_cart_item":
            did=a["old_dish_id"];new=a["new_dish_id"]
            if did not in items:fail("NOT_FOUND","Item is not in your cart.")
            q=a.get("quantity",items[did]);del items[did];items[new]=items.get(new,0)+q
        # Never let an old override silently authorize a changed item snapshot.
        co=constraints(p,json.loads(cart["constraints"]),a.get("constraints"))
        candidate=build_cart(c,p,cart,items,co,validate=True)
        if paise(candidate["total"])>paise(co["max_total"]):
            prop={k:candidate[k] for k in ("cart_id","restaurant","items","subtotal","delivery_fee","total","currency","eta_minutes")};prop.update(cart_revision=cart["revision"],current_cap=co["max_total"],proposed_cap=candidate["total"])
            # Invalidate earlier competing budget proposals, but not current valid quote
            c.execute("UPDATE challenges SET consumed=1 WHERE cart_id=? AND kind='BUDGET' AND consumed=0",(cart["id"],))
            raw,exp=new_challenge(c,user,p,cart,"BUDGET",{"items":items,"constraints":co,"quote":prop})
            result={"status":"BUDGET_OVERRIDE_REQUIRED","cart":cart_dto(c,p,cart),"proposal":prop,"challenge_id":raw,"expires_at":exp}
        else:
            cart=update_cart(c,cart,items,co);result={"status":"UPDATED","cart":cart_dto(c,p,cart)}
        idem_put(c,user,op,a,result);return result
def approve_budget(user,a):
    with tx(True) as c:
        prior=idem_get(c,user,"approve_budget_override",a)
        if prior is not None:return prior
        p=profile(c,user);cart=active_cart(c,user);row,pr=challenge(c,user,p,cart,a["challenge_id"],"BUDGET")
        co=constraints(p,json.loads(cart["constraints"]),pr["constraints"])
        items=pr["items"];snapshot=build_cart(c,p,cart,items,co,validate=True)
        wanted=pr["quote"]
        if any(snapshot[k]!=wanted[k] for k in ("items","total","eta_minutes","restaurant")):fail("CONFIRMATION_STALE","Proposed cart changed; review again.")
        cap=paise(snapshot["total"]);co["max_total"]=rupees(cap)
        cart=update_cart(c,cart,items,co,override=cap)
        result={"status":"UPDATED","cart":cart_dto(c,p,cart)}
        idem_put(c,user,"approve_budget_override",a,result);return result
def make_quote(c,p,cart,co):
    v=build_cart(c,p,cart,lines(c,cart),co,validate=True)
    if not v["items"]:fail("CART_EMPTY","Your cart is empty.")
    if "BUDGET_EXCEEDED" in v["warnings"]:fail("BUDGET_EXCEEDED","Cart exceeds approved spending limit.")
    return {k:v[k] for k in ("cart_id","restaurant","items","subtotal","delivery_fee","total","currency","eta_minutes","constraints")}|{"cart_revision":cart["revision"],"profile_revision":p["revision"],"address":{"city":p["city"],"address":p["address"],"location_kind":"actual" if p["lat"] is not None else "simulated"},"simulated":True}
def preview(user,a):
    with tx(True) as c:
        p=profile(c,user);cart=active_cart(c,user);check_revision(cart,a)
        existing=json.loads(cart["constraints"])
        co=constraints(p,existing,a.get("constraints"),override=bound(cart,p))
        q=make_quote(c,p,cart,co)
        cur=constraints(p,existing,override=bound(cart,p))
        if co!=cur:
            if a.get("high_value_challenge_id"):fail("CONFIRMATION_STALE","Constraints changed; preview again.")
            invalidate(c,cart);c.execute("UPDATE carts SET constraints=?,revision=revision+1 WHERE id=?",(canon(co),cart["id"]))
            cart=c.execute("SELECT * FROM carts WHERE id=?",(cart["id"],)).fetchone();q=make_quote(c,p,cart,co)
        if paise(q["total"])>CONFIG["highValueThresholdPaise"]:
            if not a.get("high_value_challenge_id"):
                c.execute("UPDATE challenges SET consumed=1 WHERE cart_id=? AND kind='HIGH' AND consumed=0",(cart["id"],));c.execute("UPDATE confirmations SET revoked=1 WHERE cart_id=? AND consumed=0",(cart["id"],))
                raw,ex=new_challenge(c,user,p,cart,"HIGH",q)
                return {"status":"HIGH_VALUE_REQUIRES_ACK","quote":q,"challenge_id":raw,"expires_at":ex}
            row,quote=challenge(c,user,p,cart,a["high_value_challenge_id"],"HIGH")
            if q!=quote:fail("CONFIRMATION_STALE","Quote changed; review again.")
            c.execute("UPDATE challenges SET consumed=1 WHERE hash=?",(row["hash"],))
        elif a.get("high_value_challenge_id"):fail("CONFIRMATION_STALE","High-value approval no longer applies.")
        c.execute("UPDATE confirmations SET revoked=1 WHERE cart_id=? AND consumed=0",(cart["id"],))
        raw=token();ex=now()+CONFIG["confirmationTTLSeconds"]
        c.execute("INSERT INTO confirmations(hash,owner,cart_id,revision,profile_revision,quote,expires) VALUES(?,?,?,?,?,?,?)",(digest(raw),user,cart["id"],cart["revision"],p["revision"],canon(q),ex))
        return {"status":"READY","quote":q,"confirmation_id":raw,"expires_at":iso(ex)}
STAGES=["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"]
DELAYS=[5,8,15,20]
def order_dto(c,r):
    q=json.loads(r["quote"])
    h=[{"seq":e["seq"],"status":e["status"],"occurred_at":iso(e["occurred"])} for e in c.execute("SELECT * FROM order_events WHERE order_id=? ORDER BY seq",(r["id"],))]
    return {k:q[k] for k in ("items","subtotal","delivery_fee","total","currency","eta_minutes","address","simulated")}|{"order_id":r["id"],"restaurant_id":q["restaurant"]["id"],"status":r["status"],"created_at":iso(r["created"]),"history":h,"can_cancel":r["status"] in ("PLACED","ACCEPTED")}
def place(user,a):
    with tx(True) as c:
        h=digest(a["confirmation_id"]);row=c.execute("SELECT * FROM confirmations WHERE hash=? AND owner=?",(h,user)).fetchone()
        if not row:fail("CONFIRMATION_REQUIRED","A valid confirmation from preview_order is required.")
        if row["expires"]<=now():fail("CONFIRMATION_EXPIRED","Confirmation expired; review your cart or track your existing order.")
        if row["consumed"]:
            o=c.execute("SELECT * FROM orders WHERE confirmation_hash=? AND owner=?",(h,user)).fetchone()
            if o:return {"order":order_dto(c,o),"replay":True}
            fail("CONFIRMATION_USED","Confirmation already consumed.")
        p=profile(c,user);cart=active_cart(c,user)
        if row["revoked"] or row["cart_id"]!=cart["id"] or row["revision"]!=cart["revision"] or row["profile_revision"]!=p["revision"]:fail("CONFIRMATION_STALE","Cart or profile changed; preview again.")
        q=make_quote(c,p,cart,constraints(p,json.loads(cart["constraints"]),override=bound(cart,p)))
        if q!=json.loads(row["quote"]):fail("CONFIRMATION_STALE","Quote changed; preview again.")
        oid=ident();ts=now()
        c.execute("INSERT INTO orders VALUES(?,?,?,?,?,?,?)",(oid,user,h,canon(q),"PLACED",ts,ts+DELAYS[0]/SIM_SPEED))
        c.execute("INSERT INTO order_events VALUES(?,?,?,?)",(oid,1,"PLACED",ts))
        c.execute("UPDATE confirmations SET consumed=1 WHERE hash=?",(h,));invalidate(c,cart)
        c.execute("UPDATE carts SET active=0 WHERE id=?",(cart["id"],));new_cart(c,user)
        return {"order":order_dto(c,c.execute("SELECT * FROM orders WHERE id=?",(oid,)).fetchone()),"replay":False}
def own_order(c,user,oid):
    if oid:r=c.execute("SELECT * FROM orders WHERE id=? AND owner=?",(oid,user)).fetchone()
    else:
        rows=c.execute("SELECT * FROM orders WHERE owner=? AND status NOT IN ('DELIVERED','CANCELLED') ORDER BY created DESC",(user,)).fetchall()
        if len(rows)>1:fail("CLARIFICATION_REQUIRED","You have multiple active orders. Which order?")
        r=rows[0] if rows else c.execute("SELECT * FROM orders WHERE owner=? ORDER BY created DESC LIMIT 1",(user,)).fetchone()
    if not r:fail("NOT_FOUND","Order not found.")
    return r
def track(user,a):
    with tx(True) as c:
        advance(c,now(),user)
        return order_dto(c,own_order(c,user,a.get("order_id")))
def order_list(user,a):
    with tx(True) as c:
        advance(c,now(),user)
        try:off=int(a.get("cursor","0"));assert 0<=off<=100000
        except Exception:fail("INVALID_INPUT","Invalid order cursor.")
        lim=a.get("limit",10);rs=c.execute("SELECT * FROM orders WHERE owner=? ORDER BY created DESC LIMIT ? OFFSET ?",(user,lim+1,off)).fetchall()
        return {"orders":[order_dto(c,r) for r in rs[:lim]],"next_cursor":str(off+lim) if len(rs)>lim else None}
def cancel(user,a):
    with tx(True) as c:
        advance(c,now(),user)
        r=own_order(c,user,a["order_id"])
        if r["status"]=="CANCELLED":return order_dto(c,r)
        if r["status"] not in ("PLACED","ACCEPTED"):fail("CANCEL_NOT_ALLOWED","Order is already being prepared or complete.")
        seq=c.execute("SELECT COALESCE(MAX(seq),0)+1 FROM order_events WHERE order_id=?",(r["id"],)).fetchone()[0]
        c.execute("UPDATE orders SET status='CANCELLED',next_at=NULL WHERE id=?",(r["id"],));c.execute("INSERT INTO order_events VALUES(?,?,?,?)",(r["id"],seq,"CANCELLED",now()))
        return order_dto(c,own_order(c,user,r["id"]))
def advance(c,ts,owner=None):
    # Use the scheduled transition time, not the wakeup time, so a cold
    # start catches up every elapsed stage and records the correct sequence.
    query="SELECT * FROM orders WHERE next_at IS NOT NULL AND next_at<=?"
    args=(ts,)
    if owner is not None:query+=" AND owner=?";args+=(owner,)
    for r in c.execute(query,args).fetchall():
        status,due=r["status"],r["next_at"]
        while due is not None and due<=ts and status in STAGES[:-1]:
            idx=STAGES.index(status)+1;status=STAGES[idx]
            nxt=due+DELAYS[idx]/SIM_SPEED if idx<len(DELAYS) else None
            c.execute("UPDATE orders SET status=?,next_at=? WHERE id=?",(status,nxt,r["id"]))
            c.execute("INSERT OR IGNORE INTO order_events VALUES(?,?,?,?)",(r["id"],idx+1,status,due))
            due=nxt
def tick(ts=None):
    with tx(True) as c:advance(c,now() if ts is None else ts)
HANDLERS={"search_restaurants":search,"get_menu":menu,"view_cart":view,"preview_order":preview,"place_order":place,"track_order":track,"cancel_order":cancel,"list_orders":order_list,"approve_budget_override":approve_budget}
def call(user,name,a):
    try:
        if name in ("add_to_cart","update_cart_item","remove_from_cart","replace_cart_item"):return ok(mutate(user,a,name))
        if name not in HANDLERS:fail("NOT_FOUND","Unknown tool.")
        return ok(HANDLERS[name](user,a))
    except DomainError as e:return error(e)
