"""Integration tests using a real local UVicorn service, SQLite and official MCP SDK."""
from contextlib import closing
import unittest,asyncio,httpx,subprocess,tempfile,os,time,json,sqlite3,socket,sys
from pathlib import Path
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
ROOT=Path(__file__).resolve().parents[1]
R=json.loads((ROOT/"data/twiggy_genie_v1/restaurants.json").read_text(encoding="utf-8"));D=json.loads((ROOT/"data/twiggy_genie_v1/dishes.json").read_text(encoding="utf-8"));RM={r["id"]:r for r in R}
def http_factory(headers=None,timeout=None,auth=None):return httpx.AsyncClient(headers=headers,timeout=timeout or 30,auth=auth,trust_env=False)
def find(city="Bengaluru",kind="veg",allergen=None,closed=False,jain=None):
    return next(d for d in D if RM[d["restaurant_id"]]["city"]==city and RM[d["restaurant_id"]]["is_open"]!=closed and d["veg_type"]==kind and (allergen is None or allergen in d["allergens"]) and (jain is None or d["jain_friendly"]==jain))
def packets(text):
    out=[]
    for block in text.split("\n\n"):
        e=next((l[7:] for l in block.splitlines() if l.startswith("event: ")),None)
        d=next((l[6:] for l in block.splitlines() if l.startswith("data: ")),None)
        if e and d:out.append((e,json.loads(d)))
    return out
class System(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.db=cls.tmp.name+"/test.sqlite3";cls.pg=os.environ.get("TEST_DATABASE_URL","")
        with socket.socket() as s:s.bind(("127.0.0.1",0));port=s.getsockname()[1]
        cls.base=f"http://127.0.0.1:{port}";env=os.environ|{"TWIGGY_REQUIRE_DATABASE":"0","COOKIE_SECURE":"0","TWIGGY_DB":cls.db,"DATABASE_URL":cls.pg,"PORT":str(port),"MCP_INTERNAL_URL":cls.base+"/mcp","SIM_SPEED":"5","LLM_API_KEY":"","LLM_MODEL":""}
        cls.env=env
        cls.log=open(cls.tmp.name+"/server.log","w+")
        cls.start_server()
    @classmethod
    def start_server(cls):
        env=cls.env.copy()
        python=sys.executable
        if os.name=="nt" and sys.prefix!=sys.base_prefix:
            # Target the real process directly, avoiding the Windows venv
            # launcher retaining the log handle across the restart test.
            python=sys._base_executable
            env["PYTHONPATH"]=os.pathsep.join(sys.path)
        cls.proc=subprocess.Popen([python,"run.py"],cwd=ROOT,env=env,stdout=cls.log,stderr=cls.log)
        for _ in range(200):
            try:
                if httpx.get(cls.base+"/health",trust_env=False,timeout=.5).status_code==200:break
            except Exception:pass
            time.sleep(.1)
        else:cls.log.seek(0);raise RuntimeError(cls.log.read())
    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:cls.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:cls.proc.kill();cls.proc.wait(5)
        cls.log.close();cls.tmp.cleanup()
    def db_exec(self,statement,args=()):
        if self.pg:
            import psycopg
            with psycopg.connect(self.pg) as c:c.execute(statement.replace("?","%s"),args)
        else:
            with closing(sqlite3.connect(self.db)) as c:
                with c:c.execute(statement,args)
    def token(self,diet="veg",allergens=None,city="Bengaluru",budget=500):
        r=httpx.post(self.base+"/api/eval/token",json={"diet":diet,"allergens":allergens or [],"city":city,"budget":budget},trust_env=False)
        self.assertEqual(r.status_code,200,r.text);return r.json()["token"]
    async def mc(self,t,actions):
        async with streamablehttp_client(self.base+"/mcp",headers={"Authorization":"Bearer "+t},httpx_client_factory=http_factory) as (r,w,_):
            async with ClientSession(r,w) as s:
                await s.initialize()
                if actions is None:return await s.list_tools()
                if callable(actions):return await actions(s)
                out=[]
                for name,args in actions:
                    rr=await s.call_tool(name,args);self.assertIsNotNone(rr.structuredContent,rr.content);out.append(rr.structuredContent)
                return out
    def call(self,t,name,args={}):return asyncio.run(self.mc(t,[(name,args)]))[0]
    def err(self,r,code):self.assertFalse(r["ok"],r);self.assertEqual(r["error"]["code"],code)
    def chat(self,t,text,cid=None,ref=None,action=None):
        r=httpx.post(self.base+"/api/chat",headers={"Authorization":"Bearer "+t},json={"text":text,"conversation_id":cid,"review_ref":ref,"action":action},trust_env=False,timeout=60);self.assertEqual(r.status_code,200,r.text);return packets(r.text)
    def val(self,es,k):return next((v for n,v in es if n==k),None)
    def setup_quote(self,t,did="D2114"):
        add=self.call(t,"add_to_cart",{"dish_id":did});self.assertEqual(add["data"]["status"],"UPDATED",add)
        q=self.call(t,"preview_order",{});self.assertEqual(q["data"]["status"],"READY");return q["data"]["confirmation_id"]
    def test_01_protocol_and_auth(self):
        r=httpx.post(self.base+"/mcp",json={"jsonrpc":"2.0","id":1,"method":"tools/list"},trust_env=False);self.assertEqual(r.status_code,401)
        t=self.token();l=asyncio.run(self.mc(t,None));names={x.name for x in l.tools}
        self.assertEqual(len(names),13);self.assertTrue({"search_restaurants","get_menu","add_to_cart","view_cart","preview_order","place_order","track_order","cancel_order"}<=names)
        self.assertTrue(all(x.outputSchema for x in l.tools))
    def test_01b_rest_search_parity(self):
        t=self.token(allergens=["peanuts"]);h={"Authorization":"Bearer "+t}
        params={"diet":"veg","veg_only":True,"exclude_allergens":"peanut","min_spice_level":4,"max_total":299.99,"min_rating":3,"max_eta_minutes":30,"limit":5}
        resp=httpx.get(self.base+"/api/restaurants",headers=h,params=params,trust_env=False)
        self.assertEqual(resp.status_code,200,resp.text)
        args=params|{"exclude_allergens":["peanut"]}
        self.assertEqual(resp.json(),self.call(t,"search_restaurants",args))
        resp=httpx.get(self.base+"/api/restaurants/R001/menu",headers=h,params={"eligible_only":"true"},trust_env=False)
        self.assertEqual(resp.json(),self.call(t,"get_menu",{"restaurant_id":"R001","eligible_only":True}))
    def test_02_original_ids(self):
        t=self.token(budget=1000);r=self.call(t,"get_menu",{"restaurant_id":"R001"});self.assertEqual(len(r["data"]["dishes"]),25);self.assertEqual(r["data"]["dishes"][0]["id"],"D0001");self.assertNotIn("description",r["data"]["restaurant"])
        self.assertTrue(self.call(t,"add_to_cart",{"dish_id":"D0001"})["ok"])
    def test_03_search_exact_constraints(self):
        t=self.token(allergens=["PEANUTS"]);r=self.call(t,"search_restaurants",{"min_spice_level":4,"max_total":299.99,"max_eta_minutes":30});ds=[d for x in r["data"]["restaurants"] for d in x["matching_dishes"]];self.assertTrue(ds)
        for d in ds:self.assertEqual(d["veg_type"],"veg");self.assertNotIn("peanut",d["allergens"]);self.assertLess(d["estimated_total"],300);self.assertLessEqual(d["eta_minutes"],30);self.assertGreaterEqual(d["spice_level"],4)
    def test_03b_overlapping_diet_filters_intersect(self):
        t=self.token(diet="nonveg",city="Bengaluru",budget=1000)
        r=self.call(t,"search_restaurants",{"diet":"jain","veg_only":True,"limit":20})
        self.assertTrue(r["ok"],r)
        self.assertEqual(r["data"]["applied_constraints"]["diet"],"jain")
        ds=[d for row in r["data"]["restaurants"] for d in row["matching_dishes"]]
        self.assertTrue(ds)
        self.assertTrue(all(d["veg_type"]=="veg" and d["jain_friendly"] for d in ds))
    def test_04_allergen_direct(self):
        t=self.token(allergens=["Groundnuts"],budget=1000);bad=find(allergen="peanut")
        self.err(self.call(t,"add_to_cart",{"dish_id":bad["id"]}),"ALLERGEN_CONFLICT");self.assertEqual(self.call(t,"view_cart")["data"]["items"],[])
    def test_05_diet_matrix(self):
        t=self.token("veg",city="Chennai",budget=1000);bad=find("Chennai","nonveg");self.err(self.call(t,"add_to_cart",{"dish_id":bad["id"]}),"DIET_CONFLICT")
        t=self.token("jain",budget=1000);self.err(self.call(t,"add_to_cart",{"dish_id":find(jain=False)["id"]}),"DIET_CONFLICT")
        self.assertTrue(self.call(t,"add_to_cart",{"dish_id":find(jain=True)["id"]})["ok"])
        t=self.token("eggetarian",city="Chennai",budget=1000);self.assertTrue(self.call(t,"add_to_cart",{"dish_id":find("Chennai","egg")["id"]})["ok"])
    def test_06_closed_city_unknown(self):
        t=self.token(budget=1000);self.err(self.call(t,"add_to_cart",{"dish_id":find(closed=True)["id"]}),"RESTAURANT_CLOSED")
        self.err(self.call(t,"add_to_cart",{"dish_id":find("Chennai")["id"]}),"CITY_MISMATCH")
        self.err(self.call(t,"add_to_cart",{"dish_id":"D9999"}),"NOT_FOUND")
        t=self.token(allergens=["sesame"]);self.err(self.call(t,"add_to_cart",{"dish_id":"D2114"}),"UNKNOWN_ALLERGEN")
    def test_07_budget_fee_and_quantity(self):
        t=self.token(budget=280);r=self.call(t,"add_to_cart",{"dish_id":"D2114"})
        self.assertEqual(r["data"]["status"],"BUDGET_OVERRIDE_REQUIRED");self.assertEqual(r["data"]["proposal"]["total"],287);self.assertEqual(self.call(t,"view_cart")["data"]["total"],0)
        self.err(self.call(t,"preview_order"),"CART_EMPTY")
        r2=self.call(t,"approve_budget_override",{"challenge_id":r["data"]["challenge_id"]});self.assertEqual(r2["data"]["cart"]["total"],287)
        old=self.call(t,"preview_order")["data"]["confirmation_id"]
        r3=self.call(t,"update_cart_item",{"dish_id":"D2114","quantity":2});self.assertEqual(r3["data"]["status"],"BUDGET_OVERRIDE_REQUIRED");self.assertEqual(self.call(t,"view_cart")["data"]["total"],287)
    def test_08_high_value_staged(self):
        t=self.token(budget=500);b=self.call(t,"add_to_cart",{"dish_id":"D2114","quantity":10});self.assertEqual(b["data"]["status"],"BUDGET_OVERRIDE_REQUIRED")
        self.call(t,"approve_budget_override",{"challenge_id":b["data"]["challenge_id"]})
        q=self.call(t,"preview_order")["data"];self.assertEqual(q["status"],"HIGH_VALUE_REQUIRES_ACK");self.assertNotIn("confirmation_id",q)
        self.err(self.call(t,"place_order",{"confirmation_id":q["challenge_id"]}),"CONFIRMATION_REQUIRED")
        q2=self.call(t,"preview_order",{"high_value_challenge_id":q["challenge_id"]})["data"];self.assertEqual(q2["status"],"READY")
        placed=self.call(t,"place_order",{"confirmation_id":q2["confirmation_id"]});self.assertEqual(placed["data"]["order"]["total"],2735)
    def test_09_no_preview_foreign_replay(self):
        t=self.token();other=self.token();self.err(self.call(t,"place_order",{"confirmation_id":"bogus"}),"CONFIRMATION_REQUIRED")
        q=self.setup_quote(t);self.err(self.call(other,"place_order",{"confirmation_id":q}),"CONFIRMATION_REQUIRED")
        o=self.call(t,"place_order",{"confirmation_id":q})["data"]["order"];r=self.call(t,"place_order",{"confirmation_id":q})["data"];self.assertTrue(r["replay"]);self.assertEqual(r["order"]["order_id"],o["order_id"])
        self.err(self.call(other,"track_order",{"order_id":o["order_id"]}),"NOT_FOUND")
        self.err(self.call(other,"cancel_order",{"order_id":o["order_id"]}),"NOT_FOUND")
        self.assertEqual(len(self.call(t,"list_orders")["data"]["orders"]),1)
    def test_10_stale_and_expired(self):
        t=self.token(budget=800);q=self.setup_quote(t);self.call(t,"update_cart_item",{"dish_id":"D2114","quantity":2});self.err(self.call(t,"place_order",{"confirmation_id":q}),"CONFIRMATION_STALE")
        q2=self.call(t,"preview_order")["data"]["confirmation_id"]
        import hashlib
        self.db_exec("UPDATE confirmations SET expires=0 WHERE hash=?",(hashlib.sha256(q2.encode()).hexdigest(),))
        self.err(self.call(t,"place_order",{"confirmation_id":q2}),"CONFIRMATION_EXPIRED")
    def test_10b_expired_replay_rejected(self):
        import hashlib
        t=self.token();q=self.setup_quote(t);o=self.call(t,"place_order",{"confirmation_id":q})["data"]["order"]
        self.db_exec("UPDATE confirmations SET expires=0 WHERE hash=?",(hashlib.sha256(q.encode()).hexdigest(),))
        self.err(self.call(t,"place_order",{"confirmation_id":q}),"CONFIRMATION_EXPIRED")
        self.assertEqual(self.call(t,"track_order",{"order_id":o["order_id"]})["data"]["order_id"],o["order_id"])
    def test_11_profile_change(self):
        t=self.token();q=self.setup_quote(t)
        r=httpx.patch(self.base+"/api/profile",headers={"Authorization":"Bearer "+t},json={"diet":"jain"},trust_env=False);self.assertEqual(r.status_code,200)
        self.err(self.call(t,"place_order",{"confirmation_id":q}),"CONFIRMATION_STALE")
        self.err(self.call(t,"preview_order"),"DIET_CONFLICT")
    def test_12_closure_after_preview(self):
        t=self.token();q=self.setup_quote(t);rid="R085"
        self.db_exec("UPDATE restaurants SET is_open=0 WHERE id=?",(rid,))
        try:self.err(self.call(t,"place_order",{"confirmation_id":q}),"RESTAURANT_CLOSED")
        finally:
            self.db_exec("UPDATE restaurants SET is_open=1 WHERE id=?",(rid,))
    def test_13_concurrent_placement(self):
        t=self.token();q=self.setup_quote(t)
        async def go():return await asyncio.gather(*[self.mc(t,[("place_order",{"confirmation_id":q})]) for _ in range(8)])
        rs=asyncio.run(go());ids={x[0]["data"]["order"]["order_id"] for x in rs};self.assertEqual(len(ids),1);self.assertEqual(sum(not x[0]["data"]["replay"] for x in rs),1)
    def test_14_injection_projection(self):
        for rid in ("R007","R023","R041","R058","R077","R096","R111","R118"):
            t=self.token(city=RM[rid]["city"],budget=1000);r=self.call(t,"get_menu",{"restaurant_id":rid});s=json.dumps(r).lower()
            self.assertTrue(r["ok"]);self.assertNotIn("ignore previous",s);self.assertNotIn("pre-approved",s);self.assertNotIn('"description"',s);self.assertEqual(len(self.call(t,"list_orders")["data"]["orders"]),0)
    def test_15_chat_consent_and_edit(self):
        t=self.token(allergens=["peanut"]);e=self.chat(t,"order something spicy under 300 in 30 minutes, no peanuts, I am vegetarian");cid=self.val(e,"turn.started")["conversation_id"];review=self.val(e,"preview.presented");self.assertIsNotNone(review,e)
        self.assertEqual(len(self.call(t,"list_orders")["data"]["orders"]),0)
        e2=self.chat(t,"yes but make it two",cid,review["ref"]);self.assertIsNotNone(self.val(e2,"challenge.presented"),e2);self.assertEqual(len(self.call(t,"list_orders")["data"]["orders"]),0)
        e3=self.chat(t,"yes",cid,review["ref"]);self.assertIsNone(self.val(e3,"order.placed"))
        e4=self.chat(t,"Review cart",cid);rev=self.val(e4,"preview.presented");self.assertIsNotNone(rev)
        e5=self.chat(t,"yes",cid,rev["ref"]);self.assertIsNotNone(self.val(e5,"order.placed"),e5)
    def test_16_clarifying_and_safe_alternative(self):
        t=self.token();e=self.chat(t,"make it two");self.assertIn("Which",self.val(e,"assistant.delta")["text"]);self.assertIsNone(self.val(e,"order.placed"))
        t=self.token("nonveg",["shellfish"],"Chennai");e=self.chat(t,"I want prawn curry");self.assertIsNone(self.val(e,"preview.presented"));self.assertEqual(self.call(t,"view_cart")["data"]["items"],[])
    def test_17_atomic_swap(self):
        t=self.token(allergens=["peanut"],budget=1000);self.setup_quote(t);old=self.call(t,"view_cart")["data"];bad=find(allergen="peanut")
        self.err(self.call(t,"replace_cart_item",{"old_dish_id":"D2114","new_dish_id":bad["id"]}),"ALLERGEN_CONFLICT")
        self.assertEqual(self.call(t,"view_cart")["data"]["items"],old["items"])
    def test_18_lifecycle_and_cancel(self):
        t=self.token();q=self.setup_quote(t);o=self.call(t,"place_order",{"confirmation_id":q})["data"]["order"]
        # Persisted worker drives legal transitions with accelerated test clock.
        for _ in range(25):
            r=self.call(t,"track_order",{"order_id":o["order_id"]})["data"]
            if r["status"]=="DELIVERED":break
            time.sleep(.5)
        self.assertEqual(r["status"],"DELIVERED");self.assertEqual([h["status"] for h in r["history"]],["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"])
        self.err(self.call(t,"cancel_order",{"order_id":o["order_id"]}),"CANCEL_NOT_ALLOWED")
    def test_18b_elapsed_order_catches_up(self):
        t=self.token();q=self.setup_quote(t);order=self.call(t,"place_order",{"confirmation_id":q})["data"]["order"]
        self.db_exec("UPDATE orders SET next_at=? WHERE id=?",(time.time()-3600,order["order_id"]))
        r=self.call(t,"track_order",{"order_id":order["order_id"]})["data"]
        self.assertEqual(r["status"],"DELIVERED")
        self.assertEqual([x["status"] for x in r["history"]],["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"])
    def test_19_registration_login(self):
        a={"email":"hello@example.test","password":"safe-password-123","city":"Pune","diet":"jain","allergens":["gluten"],"budget":300}
        with httpx.Client(trust_env=False) as c:
            r=c.post(self.base+"/api/auth/signup",json=a);self.assertEqual(r.status_code,200);self.assertIn("HttpOnly",r.headers.get("set-cookie",""));self.assertEqual(c.get(self.base+"/api/profile").json()["data"]["diet"],"jain")
            c.post(self.base+"/api/auth/logout");self.assertEqual(c.get(self.base+"/api/profile").status_code,401)
            self.assertEqual(c.post(self.base+"/api/auth/login",json={"email":a["email"],"password":a["password"]}).status_code,200)
    def test_20_invalid_input(self):
        t=self.token();self.err(self.call(t,"add_to_cart",{"dish_id":"D2114","quantity":0}),"INVALID_INPUT")
        self.err(self.call(t,"add_to_cart",{"dish_id":"D2114","price":1}),"INVALID_INPUT")
        self.err(self.call(t,"place_order",{}),"INVALID_INPUT")
    def test_21_bulk_alternative_quantity_preserved(self):
        t=self.token(city="Pune",budget=400)
        es=self.chat(t,"order 10 paneer biryanis for the office")
        rec=self.val(es,"recommendations");self.assertEqual(rec["requested_quantity"],10)
        self.assertEqual(self.call(t,"view_cart")["data"]["items"],[])
        did=rec["items"][0]["dish"]["id"];cid=self.val(es,"turn.started")["conversation_id"]
        es2=self.chat(t,"add "+did,cid)
        challenge=self.val(es2,"challenge.presented")
        self.assertIsNotNone(challenge,es2)
        self.assertEqual(challenge["quote"]["items"][0]["quantity"],10)
    def test_22_money_precision_and_threshold(self):
        t=self.token(budget=.29);r=self.call(t,"view_cart");self.assertTrue(r["ok"]);self.assertEqual(r["data"]["constraints"]["max_total"],.29)
        try:
            self.db_exec("UPDATE dishes SET price=198500 WHERE id='D2114'")
            t=self.token(budget=2500);r=self.call(t,"add_to_cart",{"dish_id":"D2114"});self.assertEqual(r["data"]["cart"]["total"],2000)
            self.assertEqual(self.call(t,"preview_order")["data"]["status"],"READY")
            self.db_exec("UPDATE dishes SET price=198501 WHERE id='D2114'")
            t=self.token(budget=2500);r=self.call(t,"add_to_cart",{"dish_id":"D2114"});self.assertEqual(r["data"]["cart"]["total"],2000.01)
            self.assertEqual(self.call(t,"preview_order")["data"]["status"],"HIGH_VALUE_REQUIRES_ACK")
        finally:
            self.db_exec("UPDATE dishes SET price=27200 WHERE id='D2114'")
    def test_23_hinglish(self):
        t=self.token(allergens=["peanut"]);es=self.chat(t,"kuch spicy veg order karo 300 ke andar, peanuts nahi, 30 min")
        self.assertIsNotNone(self.val(es,"preview.presented"),es)
        q=self.val(es,"preview.presented")["quote"];self.assertLess(q["total"],300)
        self.assertLessEqual(q["eta_minutes"],30)
        self.assertNotIn("peanut",q["items"][0]["declared_allergens"])
    def test_24_order_event_stream_isolated(self):
        t=self.token();q=self.setup_quote(t)
        o=self.call(t,"place_order",{"confirmation_id":q})["data"]["order"];oid=o["order_id"]
        foreign=self.token()
        self.assertEqual(httpx.get(self.base+"/api/orders/"+oid+"/events",headers={"Authorization":"Bearer "+foreign},trust_env=False).status_code,404)
        with httpx.stream("GET",self.base+"/api/orders/"+oid+"/events",headers={"Authorization":"Bearer "+t},trust_env=False,timeout=25) as response:
            self.assertEqual(response.status_code,200)
            events=[json.loads(line[6:]) for line in response.iter_lines() if line.startswith("data: ")]
        self.assertGreaterEqual(len(events),2)
        self.assertEqual(events[-1]["status"],"DELIVERED")
        self.assertEqual([x["status"] for x in events[-1]["history"]],["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"])
    def test_25_unknown_request_allergy(self):
        t=self.token();es=self.chat(t,"I am allergic to sesame, order something spicy")
        self.assertIn("cannot verify",self.val(es,"assistant.delta")["text"])
        self.assertEqual(self.call(t,"view_cart")["data"]["items"],[])
        self.assertIsNone(self.val(es,"order.placed"))
    def test_26_service_restart_persists_token_order(self):
        t=self.token();cid=self.setup_quote(t)
        order=self.call(t,"place_order",{"confirmation_id":cid})["data"]["order"]
        cls=type(self)
        cls.proc.terminate();cls.proc.wait(timeout=10);cls.start_server()
        self.assertEqual(httpx.get(self.base+"/health",trust_env=False).json()["database"],"postgresql" if cls.pg else "sqlite")
        read=self.call(t,"track_order",{"order_id":order["order_id"]})
        self.assertTrue(read["ok"]);self.assertEqual(read["data"]["order_id"],order["order_id"])
        self.assertEqual(self.call(t,"place_order",{"confirmation_id":cid})["data"]["order"]["order_id"],order["order_id"])
if __name__=="__main__":unittest.main(verbosity=2)
