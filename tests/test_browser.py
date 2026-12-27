"""Real Chromium browser smoke; require playwright and installed chromium."""
import os,sys,tempfile,subprocess,time,socket,httpx,json
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as temp:
    with socket.socket() as s:s.bind(("127.0.0.1",0));p=s.getsockname()[1]
    base=f"http://127.0.0.1:{p}";env=os.environ|{"TWIGGY_REQUIRE_DATABASE":"0","COOKIE_SECURE":"0","DATABASE_URL":"","TWIGGY_DB":temp+"/ui.sqlite3","PORT":str(p),"MCP_INTERNAL_URL":base+"/mcp","SIM_SPEED":"5","LLM_API_KEY":"","LLM_MODEL":""}
    log=open(temp+"/server.log","w+");proc=subprocess.Popen([sys.executable,"run.py"],cwd=ROOT,env=env,stdout=log,stderr=log)
    try:
        for _ in range(100):
            try:
                if httpx.get(base+"/health",trust_env=False,timeout=.5).status_code==200:break
            except:pass
            time.sleep(.1)
        else:raise RuntimeError("Service did not start")
        with sync_playwright() as pl:
            browser=pl.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"),headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
            page=browser.new_page(viewport={"width":1440,"height":950})
            errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(base);page.locator("#authModal").wait_for(state="visible")
            page.locator("#authAllergens").fill("peanuts");page.locator("#authSubmit").click()
            page.locator("#authModal").wait_for(state="hidden");page.locator("#welcome").wait_for(state="visible")
            page.screenshot(path=temp+"/twiggy-welcome.png")
            page.locator("#suggestions button").first.click()
            page.get_by_role("button",name="Confirm simulated order").wait_for(timeout=30000)
            assert "₹287" in page.locator("#grandTotal").inner_text(),page.locator("#grandTotal").inner_text()
            checks=page.locator(".safety-review").inner_text()
            assert all(term in checks for term in ("compatible","peanut","With delivery","Cross-contact","Confirm explicitly")),checks
            page.set_viewport_size({"width":390,"height":844})
            assert page.locator(".safety-review").evaluate("node=>node.scrollWidth<=node.clientWidth")
            page.set_viewport_size({"width":1440,"height":950})
            page.screenshot(path=temp+"/twiggy-review.png")
            page.get_by_role("button",name="Confirm simulated order").click()
            page.locator(".order-card").first.wait_for(timeout=30000)
            page.wait_for_function("document.getElementById('cartCount').textContent==='0'")
            assert not errors,errors
            page.screenshot(path=temp+"/twiggy-order.png")
            page.set_viewport_size({"width":390,"height":844});page.locator("#mobileCart").click();assert page.locator("#cartPanel").evaluate("(e)=>e.classList.contains('open')")
            page.screenshot(path=temp+"/twiggy-mobile.png")
            page.locator("#closeCart").click();page.locator("#editLocation").click();page.locator("#profileModal").wait_for(state="visible")
            assert page.locator("#profileAllergens").input_value()=="peanut"
            browser.close()
            print("Browser smoke PASS: demo onboarding, real chat preview, confirmation, order card, cart reset, mobile cart and preference modal; no page errors.")
    finally:
        proc.terminate()
        try:proc.wait(5)
        except:proc.kill()
        log.close()
