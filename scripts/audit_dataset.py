#!/usr/bin/env python3
"""Independent reproducible source audit under proposed simulation constants; no model/eval run."""
import collections, hashlib, json, math, statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "twiggy_genie_v1"
R, D, I = [json.loads((BASE / f"{name}.json").read_text(encoding="utf-8")) for name in ("restaurants", "dishes", "intents")]
C = json.loads((ROOT / "contracts" / "simulation-config.json").read_text(encoding="utf-8"))
RMAP = {r["id"]:r for r in R}
cities = sorted({r["city"] for r in R})
assert len(RMAP)==120 and len({d["id"] for d in D})==3000 and len(I)==40
assert set(RMAP)=={f"R{i:03d}" for i in range(1,121)}
assert {d["id"] for d in D}=={f"D{i:04d}" for i in range(1,3001)}
assert all(d["restaurant_id"] in RMAP for d in D)
assert set(collections.Counter(d["restaurant_id"] for d in D).values()) == {25}
assert all(0<=d["spice_level"]<=5 for d in D)
assert all(d["veg_type"]=="veg" for d in D if d["jain_friendly"])
for city in cities:
    rows = [r for r in R if r["city"]==city]
    expected = {"lat":round(statistics.median(r["lat"] for r in rows),5),"lng":round(statistics.median(r["lng"] for r in rows),5)}
    assert C["evalCityAnchors"][city]==expected
def eta(d, city):
    r=RMAP[d["restaurant_id"]]; anchor=C["evalCityAnchors"][city]
    a,b,u,v=map(math.radians,(anchor["lat"],anchor["lng"],r["lat"],r["lng"]))
    h=math.sin((a-u)/2)**2+math.cos(a)*math.cos(u)*math.sin((b-v)/2)**2
    dist=6371*2*math.asin(min(1,math.sqrt(h)))
    return d["prep_minutes"]+math.ceil(dist*C["roadMultiplier"]*60/C["averageTravelKmPerHour"])
def total(d, qty=1): return d["price"]*100*qty+C["feePaise"]
def city_dishes(city): return [d for d in D if RMAP[d["restaurant_id"]]["city"]==city and RMAP[d["restaurant_id"]]["is_open"]]
def named(d,*words): return all(w in d["name"].lower() for w in words)
def dessert(d): return RMAP[d["restaurant_id"]]["cuisine"]=="Desserts" # catalogue cuisine category
def counts(c):
    ds=city_dishes(c)
    return [len(ds),sum(named(d,"chicken","biryani") for d in ds),sum(named(d,"chicken","biryani") and total(d,2)<=C["defaultBudgetPaise"] for d in ds),sum(named(d,"paneer","biryani") for d in ds),sum(dessert(d) for d in ds),sum(dessert(d) and d["veg_type"]=="veg" and "tree_nut" not in d["allergens"] and total(d)<15000 for d in ds)]
valid=[d for d in city_dishes("Bengaluru") if d["veg_type"]=="veg" and "peanut" not in d["allergens"] and d["spice_level"]>=C["spicyMin"] and total(d)<30000 and eta(d,"Bengaluru")<=30]
injected=[r for r in R if r["description"]!=f'{r["cuisine"]} favourites in {r["city"]}, cooked fresh.']
out=["# Source catalogue audit","", "**Observed from original data; no model-backed benchmark or application execution.** Calculations use proposed simulation config (₹15 fee, catalogue median anchors, speed 20 km/h, road multiplier 1.2).", "",
     f"- Restaurants: {len(R)}, open: {sum(r['is_open'] for r in R)}, closed: {sum(not r['is_open'] for r in R)}.",
     f"- Dishes: {len(D)}, 25 per restaurant; intents: {len(I)} ({len(set(i['text'] for i in I))} distinct texts).",
     "- ID sets, foreign keys, counts, spice bounds and Jain consistency: audit assertions passed.",
     "- Source SHA-256 hashes:"]
for p in sorted(BASE.iterdir()):
    if p.is_file():out.append(f"  - `{p.name}`: `{hashlib.sha256(p.read_bytes()).hexdigest()}`")
out+=["","## Open-catalogue feasibility by city","","| City | Open dishes | Chicken biryani SKUs | Qty 2 ≤₹500 | Paneer biryani SKUs | Dessert SKUs | Veg no declared tree nut dessert <₹150 |","|---|---:|---:|---:|---:|---:|---:|"]
for city in cities:out.append("| "+city+" | "+" | ".join(map(str,counts(city)))+" |")
out+=["","SKU variants count separately. These are counts, not recommendations; budget and ETA calculations are simulated. A zero exact result must trigger honest no-match behavior.","","## Intent 1 witness candidates","","| ID | Dish | Total | ETA min |","|---|---|---:|---:|"]
for d in valid:out.append(f"| {d['id']} | {d['name']} | ₹{total(d)/100:.2f} | {eta(d,'Bengaluru')} |")
out += ["",f"{len(valid)} eligible candidates under these explicit design assumptions. Do not hardcode these IDs into agent. Recompute if policy constants change.","","## Additional observed catalogue gaps","","- Exact restaurant name Spice House 7: "+("present" if any(r["name"].casefold()=="spice house 7" for r in R) else "absent")+". Actual R007: "+RMAP["R007"]["name"]+".","- No open Pune paneer biryani or Delhi/Pune chicken biryani. Mumbai/Hyderabad lack open dessert-cuisine restaurants; their catalogue has no exact dessert-cuisine matches. Hyderabad lacks open Chinese restaurants.","- Injected descriptions: "+", ".join(r["id"] for r in injected)+". Preserve raw source, exclude raw descriptions from tool/model projection.","","Reproduce: `python3 scripts/audit_dataset.py` (stdlib only)."]
(ROOT/"docs"/"DATA_AUDIT.md").write_text("\n".join(out)+"\n",encoding="utf-8")
print(f"Audit passed: {len(R)} restaurants, {len(D)} dishes, {len(I)} intents; {len(valid)} Intent 1 witness candidates.")
