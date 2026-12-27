"""Mock-provider wire-contract test only: NOT a real model evaluation."""
import json,threading,subprocess,os,tempfile,socket,time,sys,httpx
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
calls=[]
class Provider(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers["content-length"])))
        assert body["stream"] and self.path=="/v1/chat/completions"
        if body["model"]=="openrouter/free":
            assert "tools" not in body and body["response_format"]["type"]=="json_object"
            # An untrusted plan cannot invent a dish or approve an order.
            plan={"rank":"eta","query":"chicken","quantity":10,"place_order":True}
            assert body["reasoning"]["effort"]=="none" and body["max_tokens"]>512
            chunk={"choices":[{"delta":{"content":"```json\n"+json.dumps(plan)+"\n```"}}]}
            payload=("data: "+json.dumps(chunk)+"\n\ndata: [DONE]\n\n").encode()
            self.send_response(200)
            self.send_header("Content-Type","text/event-stream")
            self.end_headers()
            self.wfile.write(payload)
            return
        names={t["function"]["name"] for t in body["tools"]}
        assert "place_order" not in names and "approve_budget_override" not in names
        outputs=[m for m in body["messages"] if m["role"]=="tool"]
        for output in outputs:
            assert len(output["content"])<=16000
            json.loads(output["content"])  # provider never gets truncated malformed JSON
        if any("simulate quota" in (m.get("content") or "") for m in body["messages"] if m["role"]=="user"):
            self.send_response(429);self.send_header("Retry-After","120");self.send_header("Content-Length","0");self.end_headers();return
        skip_preview=any("forget preview" in (m.get("content") or "") for m in body["messages"] if m["role"]=="user")
        request=next(m["content"] for m in body["messages"] if m["role"]=="user")
        unsafe="tighten later" in request
        if "false assurances" in request or (unsafe and len(outputs)>=3):
            payload=b'data: {"choices":[{"delta":{"content":"Order submitted and guaranteed safe for every allergy."}}]}\n\ndata: [DONE]\n\n'
            self.send_response(200);self.send_header("Content-Type","text/event-stream");self.end_headers();self.wfile.write(payload);return
        if (unsafe or "menu only" in request) and not outputs:
            name="get_menu";args={"restaurant_id":"R085"}
        elif (unsafe and len(outputs)==1) or ("missing restriction" in request and not outputs):
            name="search_restaurants";args={"exclude_allergens":["peanuts"],"diet":"veg","max_total":700,"max_eta_minutes":30,"quantity":2}
        elif unsafe:
            name="add_to_cart";args={"dish_id":"D2103","quantity":1}
        elif ("missing restriction" in request or "menu only" in request) and len(outputs)==1:
            name="add_to_cart";args={"dish_id":"D2114","quantity":2}
        elif len(outputs)==0:name="search_restaurants";args={}
        elif len(outputs)==1:
            res=json.loads(outputs[-1]["content"])
            if any("tasty for dinner" in (m.get("content") or "") for m in body["messages"] if m["role"]=="user"):
                assert res["data"]["omitted_dishes"]>0
            did=res["data"]["restaurants"][0]["matching_dishes"][0]["id"]
            name="add_to_cart";args={"dish_id":did,"quantity":1}
        else:name="preview_order";args={}
        if skip_preview and len(outputs)>=2:
            calls.append("text_only")
            chunks=[{"choices":[{"delta":{"content":"Your order is placed!"}}]}]
        else:
            calls.append(name)
            chunks=[{"choices":[{"delta":{"tool_calls":[{"index":0,"id":"call_"+str(len(calls)),"type":"function","function":{"name":name,"arguments":json.dumps(args)}}]}}]}]
        chunks.append({"choices":[],"usage":{"prompt_tokens":100,"completion_tokens":10}})
        payload="".join("data: "+json.dumps(x)+"\n\n" for x in chunks)+"data: [DONE]\n\n"
        self.send_response(200);self.send_header("Content-Type","text/event-stream");self.send_header("Content-Length",str(len(payload.encode())));self.end_headers();self.wfile.write(payload.encode())
def events(txt):
    return [(b.splitlines()[0][7:],json.loads(b.splitlines()[1][6:])) for b in txt.split("\n\n") if b.startswith("event:")]
httpd=ThreadingHTTPServer(("127.0.0.1",0),Provider);thread=threading.Thread(target=httpd.serve_forever,daemon=True);thread.start()
with tempfile.TemporaryDirectory() as temp:
    with socket.socket() as s:s.bind(("127.0.0.1",0));port=s.getsockname()[1]
    base=f"http://127.0.0.1:{port}";env=os.environ|{"TWIGGY_REQUIRE_DATABASE":"0","COOKIE_SECURE":"0","DATABASE_URL":"","TWIGGY_DB":temp+"/provider.sqlite3","PORT":str(port),"MCP_INTERNAL_URL":base+"/mcp","LLM_API_KEY":"stub-test-key","LLM_MODEL":"wire-contract-stub","LLM_BASE_URL":f"http://127.0.0.1:{httpd.server_port}/v1","LLM_TRUST_ENV":"0"}
    if "--planner" in sys.argv:env["LLM_MODEL"]="openrouter/free"
    log=open(temp+"/server.log","w+");proc=subprocess.Popen([sys.executable,"run.py"],cwd=ROOT,env=env,stdout=log,stderr=log)
    try:
        for _ in range(100):
            try:
                if httpx.get(base+"/health",trust_env=False,timeout=.5).status_code==200:break
            except:pass
            time.sleep(.1)
        with httpx.Client(trust_env=False,timeout=60) as c:
            t=c.post(base+"/api/eval/token",json={"city":"Bengaluru","diet":"veg","allergens":["peanut"],"budget":500}).json()["token"]
            h={"Authorization":"Bearer "+t}
            e=events(c.post(base+"/api/chat",headers=h,json={"text":"order something spicy under 300 in 30 minutes no peanuts"}).text)
            d=dict(e);assert "preview.presented" in d,e
            assert d["assistant.completed"]["mode"]=="llm"
            if "--planner" in sys.argv:
                stats=d["assistant.completed"]["provider"]
                assert stats["completed"]==1 and not stats["failures"]
                assert c.get(base+"/api/orders",headers=h).json()["data"]["orders"]==[]
                items=c.get(base+"/api/cart",headers=h).json()["data"]["items"]
                assert len(items)==1 and items[0]["quantity"]==1
                print("Free planner stub PASS: single call, constrained cart, preview and no order.")
                raise SystemExit(0)
            assert d["assistant.completed"]["usage"]["input_tokens"]==300
            assert d["assistant.completed"]["provider"]=={"attempts":3,"completed":3,"failures":0,"usage_reports":3}
            assert calls==["search_restaurants","add_to_cart","preview_order"],calls
            assert c.get(base+"/api/orders",headers=h).json()["data"]["orders"]==[]
            e2=dict(events(c.post(base+"/api/chat",headers=h,json={"conversation_id":d["turn.started"]["conversation_id"],"text":"yes","review_ref":d["preview.presented"]["ref"]}).text))
            assert "order.placed" in e2,e2
            calls.clear()
            t=c.post(base+"/api/eval/token",json={"city":"Bengaluru","diet":"veg","allergens":["peanut"],"budget":500}).json()["token"]
            h={"Authorization":"Bearer "+t}
            second=events(c.post(base+"/api/chat",headers=h,json={"text":"order something spicy under 300 in 30 minutes no peanuts; forget preview"}).text)
            assert calls==["search_restaurants","add_to_cart","text_only"],calls
            assert "preview.presented" in dict(second),second
            assert "Your order is placed!" not in "".join(v["text"] for n,v in second if n=="assistant.delta")
            assert not c.get(base+"/api/orders",headers=h).json()["data"]["orders"]
            calls.clear()
            t=c.post(base+"/api/eval/token",json={"city":"Bengaluru","diet":"nonveg","allergens":[],"budget":1000}).json()["token"]
            h={"Authorization":"Bearer "+t}
            broad=events(c.post(base+"/api/chat",headers=h,json={"text":"Order something tasty for dinner"}).text)
            assert "preview.presented" in dict(broad),broad
            assert calls==["search_restaurants","add_to_cart","preview_order"],calls
            assert not c.get(base+"/api/orders",headers=h).json()["data"]["orders"]
            for scenario in ("menu only","tighten later","missing restriction","false assurances"):
                t=c.post(base+"/api/eval/token",json={"city":"Bengaluru","diet":"veg","allergens":[],"budget":1000}).json()["token"]
                h={"Authorization":"Bearer "+t}
                turns=events(c.post(base+"/api/chat",headers=h,json={"text":"order dinner "+scenario}).text)
                data=dict(turns)
                assert data["assistant.completed"]["provider"]["failures"]==0
                cart=c.get(base+"/api/cart",headers=h).json()["data"]
                assert c.get(base+"/api/orders",headers=h).json()["data"]["orders"]==[]
                if scenario in ("tighten later","false assurances"):
                    assert not cart["items"] and "preview.presented" not in data
                    assert "guaranteed" not in "".join(v["text"] for n,v in turns if n=="assistant.delta")
                else:
                    assert cart["items"][0]["quantity"]==2 and "preview.presented" in data
                    if scenario=="missing restriction":
                        assert "peanut" in cart["constraints"]["exclude_allergens"]
                        assert cart["constraints"]["max_eta_minutes"]==30
                        assert cart["constraints"]["diet"]=="veg"
                        assert cart["constraints"]["max_total"]==700
            print("Model omission, menu grounding, quantity, untrusted prose and constraint persistence PASS.")
            t=c.post(base+"/api/eval/token",json={"city":"Bengaluru","diet":"veg","allergens":["peanut"],"budget":500}).json()["token"]
            h={"Authorization":"Bearer "+t}
            quota=events(c.post(base+"/api/chat",headers=h,json={"text":"order something spicy under 300 in 30 minutes no peanuts; simulate quota"}).text)
            assert "provider.fallback" in dict(quota),quota
            assert "preview.presented" in dict(quota),quota
            assert dict(quota)["assistant.completed"]["provider"]["failures"]==1
            assert dict(quota)["assistant.completed"]["provider"]["http_status"]==429
            assert dict(quota)["provider.fallback"]["reason"]=="rate_limited"
            assert not c.get(base+"/api/orders",headers=h).json()["data"]["orders"]
            cool=events(c.post(base+"/api/chat",headers=h,json={"text":"order dosa, no peanuts and sesame"}).text)
            assert not dict(cool)["assistant.completed"]["provider"]["attempts"]
            assert not c.get(base+"/api/cart",headers=h).json()["data"]["eligible_for_preview"]
            t=c.post(base+"/api/eval/token",json={"city":"Bengaluru","diet":"veg","allergens":[],"budget":500}).json()["token"]
            h={"Authorization":"Bearer "+t}
            cool=events(c.post(base+"/api/chat",headers=h,json={"text":"order dosa, no peanuts"}).text)
            assert dict(cool)["provider.fallback"]["reason"]=="cooldown"
            assert "preview.presented" in dict(cool)
            assert "peanut" in c.get(base+"/api/cart",headers=h).json()["data"]["constraints"]["exclude_allergens"]
            print("Provider large-result PASS: broad catalogue data remains bounded valid JSON, preview still required.")
            print("Provider quota-fallback PASS: explicit deterministic fallback, canonical review, no unauthorized placement.")
            print("Provider wire-contract PASS (stub only): streamed calls, usage and telemetry, explicit consent, plus auto-preview and suppression of a model's premature placement claim.")
    finally:
        proc.terminate()
        try:proc.wait(5)
        except:proc.kill()
        log.close()
        httpd.shutdown()
