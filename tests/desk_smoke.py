"""UI controls and negative checks against a disposable profile."""
import json,os,sys,threading,tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from scenario_fixture import dataset
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import Store,serve

def verify(root,artifacts):
    s=Store(root/"workspace.db")
    issues=[]
    with serve(s) as srv,sync_playwright() as pw:
        thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
        url=f"http://127.0.0.1:{srv.server_port}/"
        browser=pw.chromium.launch(headless=True,executable_path=os.getenv("FLOWSTACK_CHROMIUM"))
        p=browser.new_page(viewport={"width":1400,"height":940},accept_downloads=True)
        p.set_default_timeout(30000)
        p.on("pageerror",lambda e:issues.append(str(e)))
        def click(selector):p.locator(selector).first.click()
        def nav(k):click('#side [data-page="'+k+'"]')
        def form(op,**values):
            f=p.locator(f'[data-task="{op}"]')
            for k,v in values.items():f.locator('[name="'+k+'"]').fill(str(v))
            with p.expect_response(url+"call") as r:f.locator("button").click()
            assert r.value.ok,r.value.text()
            p.wait_for_selector('body:not([aria-busy])')
        def upload(raw):
            p.locator("#file").set_input_files(dict(name="test.json",mimeType="application/json",buffer=raw))
            p.locator("#rights").check()
            with p.expect_response(url+"preview") as response:click("#replace")
            return response.value.status
        try:
            p.goto(url);p.wait_for_selector("#demo")
            p.screenshot(path=str(artifacts/"start.png"))
            nav("data")
            before=s.request("token")
            for raw in [b'{"rows":[],"rows":[]}',b'{"rows":[],"demo":"\xff"}']:
                assert upload(raw)==400 and s.request("token")==before
            assert upload(json.dumps(dataset()).encode())==200
            click("#confirm");p.wait_for_selector("#weekly")
            form("archive_month")
            p.wait_for_selector('dialog[open] [data-desk="edition-save"]')
            click("#close")
            nav("brands")
            form("research_ads",q="mugs")
            assert p.locator("#analysis article").count()==3
            form("save_brand",brand="Atlas",product="Travel mug",audience="مسافرون")
            assert "مسافرون" in p.locator("main").inner_text()
            nav("library");form("market",q="هل")
            click("#deskResults [data-id]");click("[data-mark]");p.wait_for_selector('[data-desk="unmark"]')
            nav("trends");form("index");p.wait_for_selector("#deskResults article")
            form("explore")
            assert p.locator("#analysis article").count()>0
            form("history",days=7,through="2026-12-16")
            assert p.locator("#deskResults article").count()==2
            nav("studio")
            form("save_template",title="Coffee",pattern="{{product}} for {{audience}}")
            with p.expect_download() as dl:form("fill_template",product="Coffee",audience="مسافرون")
            assert dl.value.path().read_text(encoding="utf8")=="Coffee for مسافرون"
            form("record_test",campaign="Holiday",variant="A",metric="clicks",hypothesis="Shorter",successes=2,trials=10,date="2026-12-16")
            p.select_option('[data-task=save_deck] [name=direction]','rtl')
            form("save_deck",title="تجربة",slides="<strong>one</strong>\ntwo")
            with p.expect_download() as dl:click('[data-desk="slides"]')
            contents=dl.value.path().read_text(encoding="utf8")
            assert "&lt;strong&gt;" in contents and 'dir="rtl"' in contents
            click('[data-desk="deck"]')
            assert p.locator('[data-task=save_deck] textarea').get_attribute('dir')=='rtl'
            with p.expect_download() as dl:form("create_postral_draft",postral_brand="demo",body="Test")
            assert json.loads(dl.value.path().read_bytes())["approval"]=="pending"
            nav("home")
            p.select_option('[name=reportBrand]',"Atlas")
            click('[data-desk="reviewReport"]')
            p.wait_for_selector("dialog[open] pre")
            assert "| Atlas |" in p.locator("dialog pre").inner_text()
            click("#close")
            with p.expect_download() as dl:click('[data-desk="markdown"]')
            assert "Weekly brief" in dl.value.path().read_text(encoding="utf8")
            click("#lang")
            p.set_viewport_size({"width":390,"height":844})
            for k in ["home","library","trends","studio","brands","data"]:
                nav(k)
                assert p.evaluate("document.body.scrollWidth")<=390,k
            p.set_viewport_size({"width":1400,"height":940})
            nav("data")
            current=s.request("token");s.request("demo",dict(**current,confirm=True))
            with p.expect_response(lambda r:"/backup?" in r.url) as response:click("#backup")
            assert response.value.status==409
            assert not issues,issues
            print("PASS import bytes, preview, profiles, search, bookmarks, period comparison, tests, escaped carousel, proposal, Markdown, six RTL widths and stale backup")
        finally:
            browser.close();srv.shutdown();thread.join()
if __name__=="__main__":
    output=Path(sys.argv[1]);output.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as temp:verify(Path(temp),output)
