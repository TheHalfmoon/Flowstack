"""Bilingual support and privacy journeys using only a temporary test workspace."""
import os,sys,threading,tempfile,json,tomllib
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import Store,serve

with tempfile.TemporaryDirectory() as d, sync_playwright() as pw:
    store=Store(Path(d)/"test.db",examples=True)
    with serve(store) as http:
        thread=threading.Thread(target=http.serve_forever,daemon=True)
        thread.start()
        browser=pw.chromium.launch(executable_path=os.getenv("FLOWSTACK_CHROMIUM"),headless=True)
        page=browser.new_page()
        page.set_default_timeout(20000)
        page.add_init_script("Object.defineProperty(navigator,'clipboard',{value:{writeText:async()=>{throw Error('denied')}}})")
        base=f"http://127.0.0.1:{http.server_port}/"
        external=[];writes=[];errors=[];previews=[]
        original=store.request('token')
        def guard(r):
            if not r.url.startswith(base):external.append(r.url)
            if r.method=="POST":
                (previews if r.url==base+"preview" else writes).append(r.url)
        page.on("request",guard);page.on("pageerror",lambda ex:errors.append(str(ex)))
        def ready():page.wait_for_selector("body:not([aria-busy]) #side footer")
        def click(key):
            page.locator(key).first.click()
            ready()
        def action(a):
            scope="dialog[open] " if page.locator("dialog[open]").count() else "main "
            click(scope+f'button[data-help="{a}"]')
        def advance():click('#setup-form [type=submit]')
        def fill(key,v):page.locator(f'#setup-form [name={key}]').fill(v)
        def open_help():click('footer [data-help="home"]')
        try:
            page.goto(base);ready()
            for language in ("en","ar"):
                if language=="ar":click("#lang")
                page.route("**/*.mp4",lambda route:route.abort())
                open_help();action("tour")
                assert "3.2×" in page.locator("#walkthrough").inner_text()
                assert store.request("token")==original and not writes
                action("home");action("guides")
                assert page.locator("[data-guide=current] .warning").count()==0
                assert page.locator("[data-guide=archive] .warning").count()==1
                click("#close");open_help();action("agent")
                for client in ("Codex","Cursor","Claude Desktop"):
                    page.select_option("#agent-client",label=client)
                    action("copy")
                    text=page.locator("#agent-config").input_value()
                    assert "--stdio" in text and "Daybreak" not in text and "--allow-writes" not in text
                    config=tomllib.loads(text)["mcp_servers"] if client=="Codex" else json.loads(text)["mcpServers"]
                    assert "--stdio" in config["flowstack"]["args"]
                    expected="Copy the selected text manually." if language=="en" else "انسخ النص المحدد يدويًا."
                    assert page.locator("#agent-status").inner_text()==expected
                click("#close");open_help();action("privacy");action("preview")
                assert '"media": []' in page.locator("dialog pre").inner_text()
                action("privacy");action("clear");click("#cancel")
                assert len(store.request("state")["rows"])==66
            assert not external and not writes and len(previews)==2
            open_help();action("privacy")
            page.select_option('[data-task=withdraw] select',value="workspace")
            click('[data-task=withdraw] button[type=submit]')
            assert page.locator("#applyRemoval").is_visible()
            action("privacy");click("#close")
            assert writes==[base+"removal"] and not external
            writes.clear()
            assert original==store.request("token")
            open_help();action("setup");advance()
            assert page.locator("#modalError").inner_text() and not writes
            fill("brand","مقهى النور");action("draft")
            page.reload();ready();open_help();action("setup")
            assert page.locator('#setup-form [name=brand]').input_value()=="مقهى النور"
            fill("brand","مقهى جديد")
            fill("website","example.org");fill("handle","@cup")
            count=len(writes)
            advance();fill("product","ماء");fill("audience","جمهور")
            advance();action("previous");fill("audience","مسافرون");advance()
            preview=page.locator("#setup-form").inner_text()
            assert "https://example.org" in preview and "@cup" in preview and "مسافرون" in preview
            assert not external and len(writes)==count
            advance();page.reload();ready()
            settings=Store(store.file).request("state")["settings"]
            assert len(settings["records"])==1 and next(iter(settings["records"].values()))["audience"]=="مسافرون"
            assert "local.brandDraft" not in settings["memory"]
            click('#side [data-page=settings]')
            page.fill("#memory textarea","Coffee")
            # Discard one completed server reply. Both attempts must use the same write ID.
            before=store.request("version")
            page.evaluate("""() => {
              const send=window.fetch; window.receipts=[];
              window.fetch=async (url,options)=>{
                const r=await send(url,options);
                if(url==='/call'){
                    window.receipts.push(JSON.parse(options.body).write_id);
                    if(window.receipts.length===1)throw new TypeError('reply lost');
                    window.fetch=send
                }
                return r
              }
            }""")
            click("#memory [type=submit]")
            ids=page.evaluate("window.receipts")
            assert len(ids)==2 and ids[0] and ids[0]==ids[1]
            assert store.request("version")==before+1
            assert store.request("state")["settings"]["memory"]["audience"]=="Coffee"
            action("forget")
            assert "audience" not in store.request("state")["settings"]["memory"]
            open_help();action("privacy");action("diagnostics");action("diagnostics");click("#close")
            page.reload();ready()
            assert Store(store.file).request("state")["settings"]["memory"]["local.diagnostics"]=="off"
            click('[data-page=brands]')
            before=store.request("token")
            who=page.locator('button[data-brand]').first.get_attribute("data-brand")
            click('button[data-brand]')
            assert page.locator("#results").is_visible() and store.request("token")==before
            click('[data-page=brands]');click('button[data-watch]')
            assert store.request("state")["settings"]["watch"]==[who]
            assert store.request("version")==before["revision"]+1
            click('[data-page=library]')
            click('[data-task=public_lookup] [type=submit]')
            assert page.locator("#examples article").count()==8
            click('[data-page=studio]')
            page.fill('[data-task=generate_campaign] [name=product]',"قهوة")
            click('[data-task=generate_campaign] [type=submit]')
            assert page.locator("#exportTest").is_visible()
            click("#close")
            open_help();action("privacy");action("clear");click("#confirm")
            final=store.request("state")
            assert not final["rows"] and not errors and not external,(errors,external)
            assert original["collection"]!=final["collection"]
            assert not final["settings"]["memory"] and not final["settings"]["records"]
            page.set_viewport_size({"width":390,"height":800})
            page.locator('#top [data-help=home]').click()
            assert page.locator('dialog[open] [data-help=guides]').is_visible()
            print("PASS help, guides, Arabic draft, back/edit/confirm, no external traffic, privacy, removal, clipboard denial")
        finally:
            browser.close();http.shutdown();thread.join()
