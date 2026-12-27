import math,re,json
from decimal import Decimal,InvalidOperation
from .config import CONFIG
class DomainError(Exception):
    def __init__(self,code,message):self.code=code;self.message=message;super().__init__(message)
def fail(code,msg):raise DomainError(code,msg)
def paise(v):
    try:
        if isinstance(v,bool): raise ValueError()
        d=Decimal(str(v))*100
        if not d.is_finite() or d!=d.to_integral_value() or d<0 or d>1_000_000_000:raise ValueError()
        return int(d)
    except (ValueError,InvalidOperation,TypeError):fail("INVALID_INPUT","Invalid INR amount (up to two decimal places).")
def rupees(p):return p/100
DIETS={"jain":0,"veg":1,"eggetarian":2,"nonveg":3}
ALIASES={}
for canonical,aliases in {"peanut":["peanut","peanuts","groundnut","groundnuts","moongphali"],"tree_nut":["tree nut","tree nuts","tree_nut","tree_nuts","almond","almonds","cashew","cashews"],"dairy":["dairy","milk","milk products"],"gluten":["gluten","wheat"],"soy":["soy","soya","soybean","soybeans"],"egg":["egg","eggs","anda"],"shellfish":["shellfish","prawn","prawns","shrimp","crab"]}.items():
    for a in aliases:ALIASES[a]=canonical
def norm(x):return " ".join(re.sub(r"[^\w\s]"," ",str(x).casefold()).replace("_"," ").split())
ALIASES.update({
    "lactose":"dairy","dairy products":"dairy","doodh":"dairy","dudh":"dairy",
    "milk protein":"dairy","casein":"dairy","ghee":"dairy","paneer":"dairy",
    "cashew nuts":"tree_nut","cashew nut":"tree_nut","walnut":"tree_nut",
    "walnuts":"tree_nut","pistachio":"tree_nut","pistachios":"tree_nut",
    "kaju":"tree_nut","badam":"tree_nut","mungfali":"peanut","moongfali":"peanut",
    "mungphali":"peanut","ground nuts":"peanut","ande":"egg","shrimps":"shellfish",
    "peanut allergy":"peanut","groundnut allergy":"peanut"})
GROUPS={"nut":["peanut","tree_nut"],"nuts":["peanut","tree_nut"],"nut allergy":["peanut","tree_nut"]}
def allergens(xs):
    if not isinstance(xs,list) or len(xs)>30:fail("INVALID_INPUT","Allergens must be an array.")
    return sorted({a for x in xs if isinstance(x,str) and norm(x) for a in GROUPS.get(norm(x),[ALIASES.get(norm(x),norm(x))])})
def known_allergens(xs):return set(xs)<=set(ALIASES.values())
def normalize_city(city):
    for v in CONFIG["evalCityAnchors"]:
        if norm(v)==norm(city) or (v=="Bengaluru" and norm(city)=="bangalore"):return v
    fail("INVALID_INPUT","Unsupported city.")
def profile_from(row):
    return dict(row)|{"allergens":json.loads(row["allergens"])}
def constraints(p,existing=None,new=None,override=None):
    e=existing or {};a=new or {}
    d=p["diet"]
    for x in [e.get("diet"),a.get("diet")]:
        if x is not None:
            if x not in DIETS:fail("INVALID_INPUT","Unknown diet.")
            if DIETS[x]<DIETS[d]:d=x
    exclusions=allergens(p["allergens"]+e.get("exclude_allergens",[])+a.get("exclude_allergens",[]))
    cap=override if override is not None else p["budget"]
    for x in [e.get("max_total"),a.get("max_total")]:
        if x is not None:cap=min(cap,paise(x))
    etas=[x for x in [e.get("max_eta_minutes"),a.get("max_eta_minutes")] if x is not None]
    # An explicit new spice preference replaces the old preference, unlike safety restrictions.
    has_spice=any(a.get(x) is not None for x in ("min_spice_level","max_spice_level"))
    mi=(a if has_spice else e).get("min_spice_level");ma=(a if has_spice else e).get("max_spice_level")
    if mi is not None and ma is not None and mi>ma:fail("INVALID_INPUT","Conflicting spice range.")
    return {"diet":d,"exclude_allergens":exclusions,"max_total":rupees(cap),"max_eta_minutes":min(etas) if etas else None,"min_spice_level":mi,"max_spice_level":ma}
def eta(p,r,d):
    a=p.get("lat");b=p.get("lng")
    if a is None or b is None:a,b=CONFIG["evalCityAnchors"][p["city"]].values()
    x,y,u,v=map(math.radians,(a,b,r["lat"],r["lng"]))
    h=math.sin((x-u)/2)**2+math.cos(x)*math.cos(u)*math.sin((y-v)/2)**2
    dist=6371*2*math.asin(min(1,math.sqrt(h)))
    return d["prep_minutes"]+math.ceil(dist*CONFIG["roadMultiplier"]*60/CONFIG["averageTravelKmPerHour"])
def reasons(p,c,r,d):
    out=[]
    if r["city"]!=p["city"]:out.append("CITY_MISMATCH")
    if not r["is_open"]:out.append("RESTAURANT_CLOSED")
    diet=c["diet"]
    if (diet=="jain" and not(d["veg_type"]=="veg" and d["jain_friendly"])) or (diet=="veg" and d["veg_type"]!="veg") or (diet=="eggetarian" and d["veg_type"]=="nonveg"):out.append("DIET_CONFLICT")
    if not known_allergens(c["exclude_allergens"]):out.append("UNKNOWN_ALLERGEN")
    if set(c["exclude_allergens"]) & set(json.loads(d["allergens"])):out.append("ALLERGEN_CONFLICT")
    if c.get("max_eta_minutes") is not None and eta(p,r,d)>c["max_eta_minutes"]:out.append("ETA_EXCEEDED")
    if (c.get("min_spice_level") is not None and d["spice_level"]<c["min_spice_level"]) or (c.get("max_spice_level") is not None and d["spice_level"]>c["max_spice_level"]):out.append("SPICE_CONFLICT")
    return out
MESSAGES={"CITY_MISMATCH":"Restaurant is not in your delivery city.","RESTAURANT_CLOSED":"This restaurant is closed.","DIET_CONFLICT":"Dish is incompatible with your diet.","UNKNOWN_ALLERGEN":"Catalogue cannot verify this allergy restriction.","ALLERGEN_CONFLICT":"Dish contains a declared allergen you exclude.","ETA_EXCEEDED":"Dish cannot meet your delivery deadline.","SPICE_CONFLICT":"Dish does not meet your spice preference."}
def restaurant_dto(r):
    return {k:(bool(r[k]) if k=="is_open" else r[k]) for k in ("id","name","city","cuisine","rating","is_open","price_band","open_hours")}
def dish_dto(p,c,r,d,qty=1):
    rr=reasons(p,c,r,d)
    total=d["price"]*qty+CONFIG["feePaise"]
    if total>paise(c["max_total"]):rr.append("BUDGET_EXCEEDED")
    return {"id":d["id"],"restaurant_id":d["restaurant_id"],"name":d["name"],"veg_type":d["veg_type"],"jain_friendly":bool(d["jain_friendly"]),"spice_level":d["spice_level"],"allergens":json.loads(d["allergens"]),"price":rupees(d["price"]),"prep_minutes":d["prep_minutes"],"rating":d["rating"],"eta_minutes":eta(p,r,d),"eligible":not rr,"ineligibility_reasons":rr,"estimated_total":rupees(total),"quantity":qty}
def match(q,v):
    if not q:return True
    a=norm(q);b=norm(v)
    return a==b or a in b or all(w in b.split() for w in a.split())
