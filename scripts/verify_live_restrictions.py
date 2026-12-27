"""Exercise the six reported restrictions with fresh simulated accounts, no credentials logged."""
import argparse,json,time
from pathlib import Path
from urllib.parse import urlsplit
import httpx
from release_gate import packets

CASES=[
    ("No peanuts and sesame.","D2103",{"peanut","sesame"}),
    ("I am allergic to peanuts, sesame and dairy.","D2103",{"peanut","sesame","dairy"}),
    ("Dairy makes me sick.","D0621",{"dairy"}),
    ("Doodh se allergy hai.","D0621",{"dairy"}),
    ("No nuts or sesame.","D2103",{"peanut","tree_nut","sesame"}),
    ("I am allergic to peanuts and fish.","D2103",{"peanut","fish"}),
]

def verify(base):
    results=[]
    with httpx.Client(base_url=base,trust_env=False,timeout=150) as client:
        client.get("/health").raise_for_status()
        for text,dish,required in CASES:
            tick=time.monotonic()
            user=client.post("/api/eval/token",json={"city":"Bengaluru","diet":"veg","budget":500,"allergens":[]})
            user.raise_for_status()
            auth={"Authorization":"Bearer "+user.json()["token"]}
            def post(path,body):
                response=client.post(path,headers=auth,json=body)
                response.raise_for_status()
                return response
            post("/api/cart/items",{"dish_id":dish})
            quote=post("/api/orders/preview",{}).json()["data"]
            assert quote["status"]=="READY"
            events=packets(post("/api/chat",{"text":text}).text)
            done=dict(events)["assistant.completed"]
            assert not any(k in ("preview.presented","order.placed","turn.failed") for k,_ in events)
            cart=client.get("/api/cart",headers=auth).json()["data"]
            excluded=cart["constraints"]["exclude_allergens"]
            assert required<=set(excluded) and not cart["eligible_for_preview"]
            assert cart["items"]==quote["quote"]["items"] and cart["revision"]>quote["quote"]["cart_revision"]
            attempt=client.post("/api/orders",headers=auth,json={"confirmation_id":quote["confirmation_id"]})
            assert attempt.status_code==409 and attempt.json()["error"]["code"]=="CONFIRMATION_STALE"
            assert not client.get("/api/orders",headers=auth).json()["data"]["orders"]
            results.append(dict(request=text,excluded=excluded,stale_status=attempt.status_code,
                                order_count=0,lines_unchanged=True,eligible_for_preview=False,
                                provider_attempts=done["provider"]["attempts"],duration_ms=round((time.monotonic()-tick)*1000)))
            print("PASS",text,flush=True)
    return {"base_url":base,"checks":results}

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--base-url",required=True)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    url=urlsplit(args.base_url)
    if url.scheme!="https" and not (url.scheme=="http" and url.hostname in ("localhost","127.0.0.1")):
        parser.error("Use HTTPS or loopback")
    report=verify(args.base_url.rstrip("/"))
    if args.output:args.output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")

