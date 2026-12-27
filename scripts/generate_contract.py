#!/usr/bin/env python3
"""Generate proposed self-contained tool JSON schemas (not a running MCP server)."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def obj(props, required=()):
    return {"type":"object","properties":props,"required":list(required),"additionalProperties":False}
def s(maxlen=160, minlen=1, **kw):return {"type":"string","minLength":minlen,"maxLength":maxlen,**kw}
def integer(lo=0, hi=999999999):return {"type":"integer","minimum":lo,"maximum":hi}
def number(lo=0,hi=100000):return {"type":"number","minimum":lo,"maximum":hi}
def money():return {**number(0,10000000),"description":"INR amount. The service enforces at most two decimal places using exact integer paise."}
def en(*v):return {"type":"string","enum":list(v)}
def arr(item,maxitems=100):return {"type":"array","items":item,"maxItems":maxitems}
def null(t):return {"anyOf":[t,{"type":"null"}]}
def const(v):return {"const":v}
B={"type":"boolean"}
ID=s(128)
RID=s(4,pattern="^R[0-9]{3}$")
DID=s(5,pattern="^D[0-9]{4}$")
CITY=en("Bengaluru","Mumbai","Delhi","Hyderabad","Chennai","Pune")
DIET=en("veg","jain","eggetarian","nonveg")
ALLERGENS=arr(s(64),30)
QTY=integer(1,50)
REV=integer(0,9007199254740991)
SPICE=integer(0,5)
ETA=integer(0,1440)
DATE=s(50)
ST=en("PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED","CANCELLED")
CONSTRAINTS=obj({"diet":DIET,"exclude_allergens":ALLERGENS,"max_total":money(),"max_eta_minutes":integer(1,1440),"min_spice_level":SPICE,"max_spice_level":SPICE})
RESTAURANT=obj({"id":RID,"name":s(180),"city":CITY,"cuisine":s(100),"rating":number(0,5),"is_open":B,"price_band":integer(1,4),"open_hours":s(80)},["id","name","city","cuisine","rating","is_open","price_band","open_hours"])
DISH=obj({"id":DID,"restaurant_id":RID,"name":s(180),"veg_type":en("veg","egg","nonveg"),"jain_friendly":B,"spice_level":SPICE,"allergens":ALLERGENS,"price":money(),"prep_minutes":integer(0,240),"rating":number(0,5),"eta_minutes":ETA,"eligible":B,"ineligibility_reasons":arr(s(100),20),"estimated_total":money(),"quantity":QTY},["id","restaurant_id","name","veg_type","jain_friendly","spice_level","allergens","price","prep_minutes","rating","eta_minutes","eligible","ineligibility_reasons"])
LINE=obj({"dish_id":DID,"name":s(180),"quantity":QTY,"unit_price":money(),"line_total":money(),"declared_allergens":ALLERGENS,"veg_type":en("veg","egg","nonveg"),"jain_friendly":B,"spice_level":SPICE},["dish_id","name","quantity","unit_price","line_total","declared_allergens","veg_type","jain_friendly","spice_level"])
FULL_CONSTRAINTS=obj({"diet":DIET,"exclude_allergens":ALLERGENS,"max_total":money(),"max_eta_minutes":null(ETA),"min_spice_level":null(SPICE),"max_spice_level":null(SPICE)},["diet","exclude_allergens","max_total"])
ADDR=obj({"city":CITY,"address":null(s(250)),"location_kind":en("actual","simulated")},["city","location_kind"])
CART=obj({"cart_id":ID,"revision":REV,"restaurant":null(RESTAURANT),"items":arr(LINE,30),"subtotal":money(),"delivery_fee":money(),"total":money(),"currency":const("INR"),"eta_minutes":null(ETA),"constraints":FULL_CONSTRAINTS,"eligible_for_preview":B,"warnings":arr(s(220),30)},["cart_id","revision","restaurant","items","subtotal","delivery_fee","total","currency","eta_minutes","constraints","eligible_for_preview","warnings"])
QUOTE=obj({"cart_id":ID,"cart_revision":REV,"profile_revision":REV,"restaurant":RESTAURANT,"items":arr(LINE,30),"subtotal":money(),"delivery_fee":money(),"total":money(),"currency":const("INR"),"eta_minutes":ETA,"address":ADDR,"constraints":FULL_CONSTRAINTS,"simulated":const(True)},["cart_id","cart_revision","profile_revision","restaurant","items","subtotal","delivery_fee","total","currency","eta_minutes","address","constraints","simulated"])
PROPOSAL=obj({"cart_id":ID,"cart_revision":REV,"restaurant":RESTAURANT,"items":arr(LINE,30),"subtotal":money(),"delivery_fee":money(),"total":money(),"currency":const("INR"),"eta_minutes":ETA,"current_cap":money(),"proposed_cap":money()},["cart_id","cart_revision","restaurant","items","subtotal","delivery_fee","total","currency","eta_minutes","current_cap","proposed_cap"])
EVENT=obj({"seq":integer(1),"status":ST,"occurred_at":DATE},["seq","status","occurred_at"])
ORDER=obj({"order_id":ID,"restaurant_id":RID,"items":arr(LINE,30),"subtotal":money(),"delivery_fee":money(),"total":money(),"currency":const("INR"),"eta_minutes":ETA,"status":ST,"created_at":DATE,"address":ADDR,"history":arr(EVENT,6),"can_cancel":B,"simulated":const(True)},["order_id","restaurant_id","items","subtotal","delivery_fee","total","currency","eta_minutes","status","created_at","address","history","can_cancel","simulated"])
ERROR=obj({"code":en("INVALID_INPUT","AUTH_REQUIRED","FORBIDDEN","NOT_FOUND","ALLERGEN_CONFLICT","DIET_CONFLICT","UNKNOWN_ALLERGEN","RESTAURANT_CLOSED","CITY_MISMATCH","CART_CONFLICT","CART_EMPTY","BUDGET_EXCEEDED","ETA_EXCEEDED","SPICE_CONFLICT","STALE_CART","BUDGET_OVERRIDE_REQUIRED","HIGH_VALUE_REQUIRES_ACK","CONFIRMATION_REQUIRED","CONFIRMATION_EXPIRED","CONFIRMATION_STALE","CONFIRMATION_USED","CANCEL_NOT_ALLOWED","RATE_LIMITED","SERVICE_UNAVAILABLE","CLARIFICATION_REQUIRED","IDEMPOTENCY_CONFLICT"),"message":s(400),"field":s(80),"retryable":B},["code","message"])
FAIL=obj({"ok":const(False),"error":ERROR},["ok","error"])
def result(data):return {"type":"object","oneOf":[obj({"ok":const(True),"data":data},["ok","data"]),FAIL]}
CART_RESPONSE={"oneOf":[obj({"status":const("UPDATED"),"cart":CART},["status","cart"]),obj({"status":const("BUDGET_OVERRIDE_REQUIRED"),"cart":CART,"proposal":PROPOSAL,"challenge_id":ID,"expires_at":DATE},["status","cart","proposal","challenge_id","expires_at"])]}
PREVIEW_RESPONSE={"oneOf":[obj({"status":const("READY"),"quote":QUOTE,"confirmation_id":ID,"expires_at":DATE},["status","quote","confirmation_id","expires_at"]),obj({"status":const("HIGH_VALUE_REQUIRES_ACK"),"quote":QUOTE,"challenge_id":ID,"expires_at":DATE},["status","quote","challenge_id","expires_at"])]}
SEARCH_INPUT=obj({"query":s(),"restaurant_name":s(),"cuisine":s(100),"city":CITY,"diet":DIET,"veg_only":B,"jain_friendly":B,"exclude_allergens":ALLERGENS,"min_spice_level":SPICE,"max_spice_level":SPICE,"max_price":money(),"max_total":money(),"quantity":QTY,"min_rating":number(0,5),"max_eta_minutes":integer(1,1440),"limit":integer(1,30),"cursor":s(256)})
SEARCH_RESULT=obj({"restaurants":arr(obj({"restaurant":RESTAURANT,"matching_dishes":arr(DISH,25)},["restaurant","matching_dishes"]),30),"next_cursor":null(s(256)),"applied_constraints":FULL_CONSTRAINTS,"no_match_reason":null(s(300))},["restaurants","next_cursor","applied_constraints"])
MENU_RESULT=obj({"restaurant":RESTAURANT,"dishes":arr(DISH,25)},["restaurant","dishes"])
MUT={"expected_revision":REV,"request_id":s(128),"constraints":CONSTRAINTS}
TOOLS=[]
def tool(name,description,ins,data,readonly=False,required=True):
    TOOLS.append({"name":name,"competitionRequired":required,"description":description,"inputSchema":ins,"outputSchema":result(data),"annotations":{"readOnlyHint":readonly}})
tool("search_restaurants","Search actual same-city open restaurants and eligible dishes using profile + filters. max_price is unit INR; max_total includes quantity and delivery fee. Read-only.",SEARCH_INPUT,SEARCH_RESULT,True)
tool("get_menu","Get genuine menu for original restaurant ID; default include all dishes with eligibility; closed menus read-only.",obj({"restaurant_id":RID,"query":s(),"eligible_only":B},["restaurant_id"]),MENU_RESULT,True)
tool("add_to_cart","BUDGET_OVERRIDE_REQUIRED means the cart has NOT changed. Ask before approving the exact proposal. Merge positive quantity of actual dish into user's cart. Validate full candidate; above cap returns pending proposal without cart change.",obj({"dish_id":DID,"restaurant_id":RID,"quantity":{**QTY,"default":1},**MUT},["dish_id"]),CART_RESPONSE)
tool("view_cart","View current authenticated user's cart; no arbitrary owner.",obj({}),CART,True)
tool("preview_order","Show exact validated quote. Above INR 2000 first returns separate challenge, not valid confirmation. Provide challenge only after explicit high-value acknowledgment. Never creates order.",obj({"expected_revision":REV,"constraints":CONSTRAINTS,"high_value_challenge_id":ID}),PREVIEW_RESPONSE)
tool("place_order","Place simulated order only after explicit user consent to a ready quote and valid server-issued confirmation. Atomic one-time creation; identical replay recovers prior order.",obj({"confirmation_id":ID,"request_id":s(128)},["confirmation_id"]),obj({"order":ORDER,"replay":B},["order","replay"]))
tool("track_order","Get owner's order by ID or latest unambiguous order.",obj({"order_id":ID}),ORDER,True)
tool("cancel_order","Cancel own eligible PLACED or ACCEPTED order after explicit request; terminal cancellation.",obj({"order_id":ID,"reason":s(180),"request_id":s(128)},["order_id"]),ORDER)
tool("update_cart_item","BUDGET_OVERRIDE_REQUIRED means the cart has NOT changed. Ask before approving the exact proposal. Set positive absolute quantity of existing line; over-cap proposal does not mutate cart.",obj({"dish_id":DID,"quantity":QTY,**MUT},["dish_id","quantity"]),CART_RESPONSE,required=False)
tool("remove_from_cart","Remove existing line and invalidate previews.",obj({"dish_id":DID,"expected_revision":REV,"request_id":s(128)},["dish_id"]),CART_RESPONSE,required=False)
tool("replace_cart_item","BUDGET_OVERRIDE_REQUIRED means the cart has NOT changed. Ask before approving the exact proposal. Atomically replace existing item with actual eligible dish; preserve quantity if omitted. Failed replacement leaves old cart.",obj({"old_dish_id":DID,"new_dish_id":DID,"quantity":QTY,**MUT},["old_dish_id","new_dish_id"]),CART_RESPONSE,required=False)
tool("list_orders","List owned orders in reverse chronological direction, bounded pages.",obj({"limit":integer(1,30),"cursor":s(256)}),obj({"orders":arr(ORDER,30),"next_cursor":null(s(256))},["orders","next_cursor"]),True,False)
tool("approve_budget_override","Only after explicit user approval of displayed higher-cost proposal. Applies exactly the server-bound proposed cart; neither high-value acknowledgement nor order placement.",obj({"challenge_id":ID,"request_id":s(128)},["challenge_id"]),CART_RESPONSE,required=False)
manifest={"contractVersion":"1.1-proposed","status":"design only; schemas must be registered and tested in official SDK","jsonSchemaDialect":"https://json-schema.org/draft/2020-12/schema","endpoint":"/mcp","auth":"Bearer per user","tools":TOOLS}
(ROOT/"contracts"/"mcp-tools.json").write_text(json.dumps(manifest,indent=2)+"\n")
print(len(TOOLS),"tool schemas generated")
