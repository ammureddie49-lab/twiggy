#!/usr/bin/env python3
"""Independent real MCP client: discovery and read-only safe smoke, no order created."""
import argparse,asyncio,httpx,json
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
def factory(headers=None,timeout=None,auth=None):return httpx.AsyncClient(headers=headers,timeout=timeout or 30,auth=auth,trust_env=False)
async def main(base):
    async with httpx.AsyncClient(trust_env=False) as c:
        r=await c.post(base+"/api/eval/token",json={"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500});r.raise_for_status();token=r.json()["token"]
    async with streamablehttp_client(base+"/mcp",headers={"Authorization":"Bearer "+token},httpx_client_factory=factory) as (rd,wr,_):
        async with ClientSession(rd,wr) as s:
            i=await s.initialize();print("Protocol:",i.protocolVersion)
            tools=await s.list_tools();print("Tools:",", ".join(t.name for t in tools.tools))
            assert len(tools.tools)>=8
            menu=await s.call_tool("get_menu",{"restaurant_id":"R001"});assert menu.structuredContent["ok"];assert len(menu.structuredContent["data"]["dishes"])==25
            results=await s.call_tool("search_restaurants",{"diet":"veg","max_total":299.99,"min_spice_level":4,"max_eta_minutes":30,"exclude_allergens":["peanut"]})
            print("Matching restaurants:",len(results.structuredContent["data"]["restaurants"]))
            invalid=await s.call_tool("place_order",{"confirmation_id":"not-a-real-confirmation"})
            assert invalid.isError;print("Forged confirmation blocked:",invalid.structuredContent["error"]["code"])
            print("Remote MCP smoke PASS (no order placed).")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base-url",default="http://localhost:8000");args=p.parse_args();asyncio.run(main(args.base_url.rstrip("/")))
