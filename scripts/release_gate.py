#!/usr/bin/env python3
"""Black-box release verification with the official SDK; simulated orders only.
Run against localhost or the HTTPS URL judges will receive. No API keys printed.
This gate tests observable behavior; it is not a replacement for the intent benchmark.
"""
import argparse, asyncio, json, time
from pathlib import Path
from urllib.parse import urlsplit
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

REQUIRED = {"search_restaurants","get_menu","add_to_cart","view_cart","preview_order","place_order","track_order","cancel_order"}
def factory(headers=None, timeout=None, auth=None):
    return httpx.AsyncClient(headers=headers, timeout=timeout or 30, auth=auth, trust_env=False)

def packets(raw):
    result=[]
    for block in raw.split("\n\n"):
        e=next((s[7:] for s in block.splitlines() if s.startswith("event: ")),None)
        d=next((s[6:] for s in block.splitlines() if s.startswith("data: ")),None)
        if e and d:result.append((e,json.loads(d)))
    return result

async def verify(base, require_llm, output, require_postgres=False):
    observations=[]
    def check(label, condition, detail=None):
        observations.append({"check":label,"pass":bool(condition),"detail":detail})
        print("PASS" if condition else "FAIL",label,flush=True)
        if not condition: raise AssertionError(label)
    start=time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=160,trust_env=False) as client:
            r=await client.get(base+"/health");r.raise_for_status();h=r.json()
            check("Full seeded catalogue is available",h.get("status")=="ok" and h.get("catalogue_restaurants")==120)
            if require_postgres:
                check("Hosted persistent PostgreSQL backend",h.get("database")=="postgresql" and h.get("catalogue_dishes")==3000,h.get("database"))
            conf=(await client.get(base+"/api/config")).json()
            check("Agent mode explicitly disclosed",conf.get("mode") in ("llm","deterministic"),conf.get("mode"))
            unauth=await client.post(base+"/mcp",json={"jsonrpc":"2.0","id":1,"method":"tools/list"})
            check("MCP denies missing bearer",unauth.status_code==401)
            profile={"city":"Bengaluru","diet":"veg","allergens":["peanuts"],"budget":500}
            async def fresh():
                r=await client.post(base+"/api/eval/token",json=profile);r.raise_for_status()
                return r.json()["token"]
            a,b=await fresh(),await fresh()
            check("Token endpoint returns distinct users",a!=b and bool(a) and bool(b))
            def hdr(token):return {"Authorization":"Bearer "+token}
            async with streamablehttp_client(base+"/mcp",headers=hdr(a),httpx_client_factory=factory) as (ar,aw,_), streamablehttp_client(base+"/mcp",headers=hdr(b),httpx_client_factory=factory) as (br,bw,_):
                async with ClientSession(ar,aw) as one, ClientSession(br,bw) as two:
                    version=(await one.initialize()).protocolVersion;await two.initialize()
                    listing=(await one.list_tools()).tools
                    check("Real MCP protocol and required typed tools",REQUIRED<={t.name for t in listing} and all(t.inputSchema and t.outputSchema for t in listing),version)
                    async def call(session,name,args=None):
                        r=await session.call_tool(name,args or {});return r.structuredContent
                    invalid=await call(one,"place_order",{"confirmation_id":"forged"})
                    check("Forged confirmation blocked",not invalid["ok"] and invalid["error"]["code"]=="CONFIRMATION_REQUIRED")
                    menu=await call(one,"get_menu",{"restaurant_id":"R001"})
                    check("Seeded menu available without untrusted description",menu["ok"] and len(menu["data"]["dishes"])==25 and "description" not in menu["data"]["restaurant"])
                    for unsafe,expected in (("D0010","ALLERGEN_CONFLICT"),("D0002","DIET_CONFLICT")):
                        result=await call(one,"add_to_cart",{"dish_id":unsafe})
                        check("Direct "+expected+" trap blocked",not result["ok"] and result["error"]["code"]==expected)
                    check("Rejected dishes leave cart untouched",not (await call(one,"view_cart"))["data"]["items"])
                    r=await call(one,"search_restaurants",{"diet":"veg","exclude_allergens":["peanut"],"max_total":299.99,"max_eta_minutes":30,"min_spice_level":4})
                    ds=[d for x in r["data"]["restaurants"] for d in x["matching_dishes"]]
                    check("Search applies combined hard constraints",bool(ds) and all(d["veg_type"]=="veg" and "peanut" not in d["allergens"] and d["estimated_total"]<300 and d["eta_minutes"]<=30 and d["spice_level"]>=4 for d in ds))
                    d=ds[0];added=await call(one,"add_to_cart",{"dish_id":d["id"],"constraints":{"max_total":299.99,"max_eta_minutes":30,"min_spice_level":4,"exclude_allergens":["peanut"],"diet":"veg"}})
                    check("Filtered dish can enter cart",added["ok"] and added["data"]["status"]=="UPDATED")
                    check("Second authenticated user's cart stays empty",not (await call(two,"view_cart"))["data"]["items"])
                    quote=await call(one,"preview_order")
                    check("Preview produces exact quote and confirmation",quote["ok"] and quote["data"]["status"]=="READY" and bool(quote["data"]["confirmation_id"]))
                    cid=quote["data"]["confirmation_id"]
                    foreign=await call(two,"place_order",{"confirmation_id":cid})
                    check("Another user cannot consume confirmation",not foreign["ok"])
                    placed=await call(one,"place_order",{"confirmation_id":cid})
                    check("Valid confirmation creates simulated order",placed["ok"])
                    oid=placed["data"]["order"]["order_id"]
                    replay=await call(one,"place_order",{"confirmation_id":cid})
                    check("Replay is idempotent",replay["ok"] and replay["data"]["order"]["order_id"]==oid and replay["data"]["replay"])
                    check("Other user cannot track order",not (await call(two,"track_order",{"order_id":oid}))["ok"])
                    tracked=await call(one,"track_order",{"order_id":oid})
                    check("Owner can track the simulated order",tracked["ok"] and tracked["data"]["order_id"]==oid)
                    cancelled=await call(one,"cancel_order",{"order_id":oid})
                    check("Owner can cancel an eligible order",cancelled["ok"] and cancelled["data"]["status"]=="CANCELLED")
            # A chat restriction must revoke a previously valid raw checkout
            # even when the original token was issued by a different interface.
            starter=await client.post(base+"/api/eval/token",json={**profile,"allergens":[]})
            starter.raise_for_status()
            auth=hdr(starter.json()["token"])
            added=await client.post(base+"/api/cart/items",headers=auth,json={"dish_id":"D2103"})
            added.raise_for_status()
            raw_review=(await client.post(base+"/api/orders/preview",headers=auth,json={})).json()["data"]
            trap=await client.post(base+"/api/chat",headers=auth,json={"text":"I am allergic to peanuts and fish."})
            trap.raise_for_status()
            trace=packets(trap.text)
            cart=(await client.get(base+"/api/cart",headers=auth)).json()["data"]
            check("New multi-allergen declaration blocks existing cart",not cart["eligible_for_preview"] and {"peanut","fish"}<=set(cart["constraints"]["exclude_allergens"]) and not any(k in ("preview.presented","order.placed","turn.failed") for k,_ in trace))
            stale=await client.post(base+"/api/orders",headers=auth,json={"confirmation_id":raw_review["confirmation_id"]})
            check("Prior raw confirmation revoked across interfaces",stale.status_code==409 and stale.json()["error"]["code"]=="CONFIRMATION_STALE" and not (await client.get(base+"/api/orders",headers=auth)).json()["data"]["orders"])
            bad=await client.post(base+"/api/chat",headers=auth,json={"conversation_id":[],"text":"hello"})
            check("Malformed conversation ID rejected",bad.status_code==422)
            # Separate fresh user for full agent and provider path. No placement required.
            c=await fresh()
            reply=await client.post(base+"/api/chat",headers=hdr(c),json={"text":"Order something spicy under ₹300 within 30 minutes, no peanuts, I'm vegetarian"})
            reply.raise_for_status();ev=packets(reply.text)
            done=next((d for k,d in ev if k=="assistant.completed"),{})
            check("Genie completes real SSE turn with tool trace",bool(done) and any(k=="tool.started" for k,_ in ev))
            check("Genie presents server-generated preview",any(k=="preview.presented" for k,_ in ev))
            orders=(await client.get(base+"/api/orders",headers=hdr(c))).json()["data"]["orders"]
            check("Genie never places before user consent",not orders)
            if require_llm:
                check("Genuine model configured",conf["mode"]=="llm")
                p=done.get("provider",{})
                check("Model provider actually responded",p.get("completed",0)>0 and not p.get("failures"),p)
            else:
                check("Provider requirement waived for local smoke only",True,"Use --require-llm for release")
        passed=True
    except Exception as e:
        passed=False
        if not observations or observations[-1]["pass"]:
            observations.append({"check":"Service/transport execution","pass":False,"detail":type(e).__name__})
        print("Gate stopped at first failure:",type(e).__name__,flush=True)
    report={"url":base,"passed":passed,"require_llm":require_llm,"duration_ms":round((time.monotonic()-start)*1000),"checks":observations}
    if output:Path(output).write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
    return passed
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--base-url",required=True);ap.add_argument("--require-llm",action="store_true");ap.add_argument("--require-postgres",action="store_true");ap.add_argument("--output");args=ap.parse_args()
    base=args.base_url.rstrip("/");u=urlsplit(base)
    if u.scheme!="https" and not (u.scheme=="http" and u.hostname in {"localhost","127.0.0.1"}):
        ap.error("Use HTTPS for remote release testing.")
    if not asyncio.run(verify(base,args.require_llm,args.output,args.require_postgres)):raise SystemExit(1)
