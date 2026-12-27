#!/usr/bin/env python3
"""Real official Inspector CLI check; short-lived simulated bearer never printed."""
import argparse,json,shutil,subprocess,httpx
from urllib.parse import urlsplit
def run(base):
    u=urlsplit(base)
    if u.scheme!="https" and not (u.scheme=="http" and u.hostname in {"localhost","127.0.0.1"}):
        raise SystemExit("Use HTTPS for a remote server.")
    with httpx.Client(timeout=120,trust_env=False) as c:
        r=c.post(base+"/api/eval/token",json={"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500})
        r.raise_for_status();token=r.json()["token"]
    npx=shutil.which("npx.cmd") or shutil.which("npx")
    if not npx:raise SystemExit("Node.js/npm is required for Inspector smoke.")
    command=[npx,"--yes","@modelcontextprotocol/inspector@2.21.0","--cli","--server-url",base+"/mcp","--transport","http","--header","Authorization: Bearer "+token,"--format","json"]
    def call(*extra):
        p=subprocess.run(command+list(extra),capture_output=True,text=True,timeout=240)
        if p.returncode:
            print(p.stderr.replace(token,"[REDACTED]")[:1000]);raise SystemExit("Inspector CLI failed.")
        v=json.loads(p.stdout);return v.get("result",v)
    names={x["name"] for x in call("--method","tools/list")["tools"]}
    assert {"search_restaurants","get_menu","add_to_cart","view_cart","preview_order","place_order","track_order","cancel_order"}<=names
    v=call("--method","tools/call","--tool-name","view_cart")
    data=v.get("structuredContent") or json.loads(v["content"][0]["text"])
    assert data["ok"] and not data["data"]["items"]
    print("Official MCP Inspector 2.21.0 PASS:",len(names),"tools and authenticated isolated view_cart.")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base-url",required=True);run(p.parse_args().base_url.rstrip("/"))
