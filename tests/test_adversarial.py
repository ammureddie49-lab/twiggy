"""Independent safety cases. Use the current app or an extracted baseline via APP_ROOT."""
import json,os,sys,time,tempfile,socket,subprocess,unittest
from pathlib import Path
import httpx
ROOT=Path(os.getenv("APP_ROOT",Path(__file__).resolve().parents[1])).resolve()
sys.path.insert(0,str(ROOT))
from twiggy.agent import parse,affirmative
from twiggy.domain import allergens
class ParseCases(unittest.TestCase):
    pass
def restriction(text,expected):
    def case(self):
        actual=parse(text)["constraints"].get("exclude_allergens",[])
        self.assertTrue(set(expected)<=set(actual),actual)
    return case
for i,(text,expected) in enumerate([
 ("No peanuts and sesame",["peanut","sesame"]),
 ("I am allergic to peanuts, sesame and dairy",["peanut","sesame","dairy"]),
 ("Dairy makes me sick",["dairy"]),("Doodh se allergy hai",["dairy"]),
 ("No nuts or sesame",["tree_nut","peanut","sesame"]),
 ("I am allergic to peanuts and fish",["peanut","fish"]),
 ("Avoid milk and eggs",["dairy","egg"]),("lactose intolerant",["dairy"]),
 ("Mujhe moongphali se allergy hai",["peanut"]),("nut-free",["tree_nut","peanut"]),
 ("I can't eat walnuts or soy",["tree_nut","soy"]),("gluten free",["gluten"]),
 ("avoid peanuts, tree nuts and shellfish",["tree_nut","peanut","shellfish"]),
 ("No peanuts and mustard seeds",["peanut","mustard seeds"]),
 ("no peanuts or milk or eggs",["peanut","dairy","egg"]),
 ("Allergic to peanuts & dairy",["peanut","dairy"])
]):
    setattr(ParseCases,f"test_restriction_{i:02}",restriction(text,expected))
class Intent(unittest.TestCase):
    def test_time(self):
        self.assertEqual(parse("within 30 minutes")["constraints"],{"max_eta_minutes":30})
    def test_quantity(self):self.assertEqual(parse("please send two masala dosas")["quantity"],2)
    def test_hinglish(self):self.assertTrue(affirmative("haan ji"))
    def test_caution(self):self.assertFalse(affirmative("yes but no peanuts"))
    def test_alias(self):self.assertEqual(allergens(["nuts"]),["peanut","tree_nut"])
    def test_time_then_money(self):self.assertEqual(parse("within 30 minutes under ₹300")["constraints"]["max_total"],299.99)
class Turns(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        with socket.socket() as s:
            s.bind(("127.0.0.1",0));port=s.getsockname()[1]
        cls.base=f"http://127.0.0.1:{port}"
        env=os.environ|dict(PORT=str(port),TWIGGY_DB=cls.tmp.name+"/qa.db",DATABASE_URL=os.getenv("TEST_DATABASE_URL",""),TWIGGY_REQUIRE_DATABASE="0",LLM_API_KEY="",LLM_MODEL="",MCP_INTERNAL_URL=cls.base+"/mcp")
        cls.proc=subprocess.Popen([sys.executable,"-m","uvicorn","twiggy.app:app","--port",str(port),"--log-level","warning"],cwd=ROOT,env=env)
        cls.client=httpx.Client(base_url=cls.base,timeout=60,trust_env=False)
        for _ in range(200):
            try:
                if cls.client.get("/health").is_success:return
            except httpx.TransportError:pass
            time.sleep(.1)
        cls.tearDownClass()
        raise RuntimeError("startup")
    @classmethod
    def tearDownClass(cls):
        cls.client.close();cls.proc.terminate();cls.proc.wait(10);cls.tmp.cleanup()
    def setUp(self):
        token=self.client.post("/api/eval/token",json=dict(city="Bengaluru",diet="veg",allergens=[],budget=1000)).json()["token"]
        self.h={"Authorization":"Bearer "+token};self.cid=None
    def chat(self,text,ref=None,action=None):
        r=self.client.post("/api/chat",headers=self.h,json=dict(text=text,review_ref=ref,action=action,conversation_id=self.cid))
        r.raise_for_status()
        ev={b.splitlines()[0][7:]:json.loads(b.splitlines()[1][6:]) for b in r.text.split("\n\n") if b.startswith("event: ")}
        self.assertNotIn("turn.failed",ev)
        self.cid=ev["turn.started"]["conversation_id"]
        return ev
    def cart(self):return self.client.get("/api/cart",headers=self.h).json()["data"]
    def orders(self):return self.client.get("/api/orders",headers=self.h).json()["data"]["orders"]
    def review(self,did="D2114"):return self.chat("add "+did)["preview.presented"]["ref"]
    def test_readonly(self):
        ref=self.review()
        self.chat("What is the total?")
        self.chat("yes",ref)
        self.assertEqual(len(self.orders()),1)
    def test_unknown(self):
        self.chat("Order dosa, no peanuts and sesame")
        self.assertFalse(self.cart()["items"])
    def test_vegan(self):
        self.chat("Order a vegan dosa")
        self.assertFalse(self.cart()["items"])
    def test_existing(self):
        ref=self.review("D2103")
        self.chat("I am allergic to peanuts")
        self.chat("yes",ref)
        self.assertFalse(self.orders())
        self.assertFalse(self.cart()["eligible_for_preview"])
        self.assertNotIn("preview.presented",self.chat("review cart"))
    def test_ambiguous(self):
        ref=self.review()
        self.chat("yes but no peanuts",ref,"confirm")
        self.assertFalse(self.orders())
    def test_cancel(self):
        ref=self.review();self.chat("yes",ref)
        self.chat("Don't cancel my order")
        self.assertNotEqual(self.orders()[0]["status"],"CANCELLED")
    def test_browse(self):
        self.assertIn("recommendations",self.chat("Where can I get a good biryani?"))
        self.assertFalse(self.cart()["items"])
    def test_family(self):
        self.review();self.chat("swap for something less spicy")
        d=self.cart()["items"][0]
        self.assertIn("dosa",d["name"].lower());self.assertLess(d["spice_level"],4)
    def test_bad_id(self):
        for bad in ([],{},42,"bad id"):
            self.assertEqual(self.client.post("/api/chat",headers=self.h,json=dict(text="hello",conversation_id=bad)).status_code,422)
    def test_quantity(self):
        self.chat("Please send two masala dosas")
        self.assertEqual(self.cart()["items"][0]["quantity"],2)
    def test_changed_budget(self):
        self.chat("Order a dosa under 300")
        self.chat("change my budget to 600")
        self.assertEqual(self.cart()["constraints"]["max_total"],600)
        self.assertFalse(self.orders())
    def test_no_unconfirmed(self):
        self.review();self.chat("yes","unrelated")
        self.assertFalse(self.orders())
    def test_raw_review_revoked(self):
        self.review("D2103")
        quote=self.client.post("/api/orders/preview",headers=self.h,json={}).json()["data"]
        self.chat("No peanuts and sesame")
        result=self.client.post("/api/orders",headers=self.h,json={"confirmation_id":quote["confirmation_id"]})
        self.assertEqual(result.status_code,409)
        self.assertEqual(result.json()["error"]["code"],"CONFIRMATION_STALE")
        self.assertFalse(self.orders())
    def test_other_channel(self):
        self.chat("No peanuts")
        result=self.client.post("/api/cart/items",headers=self.h,json={"dish_id":"D2103"})
        self.assertTrue(result.is_success)
        self.assertNotIn("preview.presented",self.chat("review cart"))
        self.assertFalse(self.cart()["eligible_for_preview"])
    def test_budget_profile_ceiling(self):
        self.review()
        self.chat("change budget to 5000")
        self.assertEqual(self.cart()["constraints"]["max_total"],1000)
        self.assertIn("challenge.presented",self.chat("make it five"))
        self.assertEqual(self.cart()["items"][0]["quantity"],1)
    def test_hinglish_checkout(self):
        ref=self.review()
        self.chat("haan ji",ref)
        self.assertEqual(len(self.orders()),1)
        self.assertFalse(self.cart()["items"])
    def test_two_approvals_above_threshold(self):
        self.review()
        budget=self.chat("make it ten")["challenge.presented"]
        self.assertEqual(budget["kind"],"BUDGET")
        high=self.chat("yes",budget["ref"])["challenge.presented"]
        self.assertEqual(high["kind"],"HIGH")
        self.assertFalse(self.orders())
        final=self.chat("yes",high["ref"])["preview.presented"]
        self.assertFalse(self.orders())
        self.chat("yes",final["ref"])
        self.assertEqual(len(self.orders()),1)
    def test_previous_eligible(self):
        ref=self.review()
        self.chat("yes",ref)
        ev=self.chat("my usual")
        self.assertEqual(ev["recommendations"]["items"][0]["dish"]["id"],"D2114")
        self.assertFalse(self.cart()["items"])
    def test_budget_not_quantity(self):
        self.chat("Order under 300 dosa")
        self.assertEqual(self.cart()["items"][0]["quantity"],1)
    def test_impossible_quantity(self):
        self.chat("Order 55 dosas")
        self.assertFalse(self.cart()["items"])
    def test_new_deadline(self):
        ref=self.review()
        self.chat("within 1 minute")
        self.chat("yes",ref)
        self.assertFalse(self.orders())
        self.assertFalse(self.cart()["eligible_for_preview"])
    def test_get_bad_id(self):
        self.assertEqual(self.client.get("/api/conversations/malformed",headers=self.h).status_code,422)
if __name__=="__main__":unittest.main(verbosity=2)
