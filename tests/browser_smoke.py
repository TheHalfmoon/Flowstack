from pathlib import Path
import sys,tempfile,threading,json
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from app import Store,serve
with tempfile.TemporaryDirectory() as folder, serve(Store(Path(folder)/'test.db',examples=True)) as srv, sync_playwright() as pw:
    worker=threading.Thread(target=srv.serve_forever,daemon=True);worker.start()
    browser=pw.chromium.launch(headless=True,executable_path=__import__('os').environ.get('FLOWSTACK_CHROMIUM'))
    page=browser.new_page(viewport={'width':1440,'height':960},accept_downloads=True)
    page.set_default_timeout(30000);errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.on('response',lambda r:errors.append(str(r.status)+' '+r.url) if r.status>=400 else None)
    page.goto('http://127.0.0.1:'+str(srv.server_port)+'/')
    page.wait_for_selector('[data-page=studio]')
    page.screenshot(path=folder+'/overview.png')
    def click(sel):page.locator(sel).first.click()
    try:
        with page.expect_download() as weekly:click('#weekly')
        assert 'P1-01' in Path(weekly.value.path()).read_text(encoding='utf8')
        assert page.locator('.focus .white').evaluate("el=>getComputedStyle(el).color")!='rgb(255, 255, 255)'
        click('.focus .white');page.wait_for_selector('dialog[open]');click('#close')
        click('[data-page=library]')
        def order():
            return page.locator('#results [data-id]').evaluate_all('els=>els.map(x=>x.dataset.id)')
        first=order()
        total=page.locator('#results h2').inner_text()
        assert len(first)==20 and '66' in total
        click('#results [data-move="20"]')
        assert first!=order()
        page.select_option('#filter select[name=platform]','Reels')
        page.fill('#filter [name=since]','2026-12-27')
        page.fill('#filter [name=through]','2026-12-29')
        page.select_option('#filter [name=sort]','date')
        click('#filter button[type=submit]')
        assert order()==['P1-10','P3-10','P1-09'],order()
        click('#filter [data-page=library]')
        assert first==order() and page.locator('#results h2').inner_text()==total
        click('#results [data-id="P1-10"]')
        assert page.locator('dialog a.original').get_attribute('href')=='https://studio0.example/maya/9'
        click('#close')
        page.select_option('select[name=kind]','ad')
        click('#filter button[type=submit]')
        print('ads',page.locator('#results [data-id]').evaluate_all('els=>els.map(x=>x.dataset.id)'))
        assert page.locator('#results [data-id]').first.get_attribute('data-id')=='AD-1'
        # Hold a real response after receipt so cancellation races a late success.
        def search():
            click('[data-task=market] [type=submit]')
        page.fill('[data-task=market] [name=q]','Coffee')
        search()
        page.wait_for_selector('#deskResults [data-id]')
        previous=page.locator('#deskResults').inner_html()
        page.evaluate("""() => {
          window.originalFetch=window.fetch
          window.fetch=async (...args)=>{
            const r=await originalFetch(...args)
            window.received=(window.received||0)+1
            return await new Promise(resolve=>{
              window.resumeSearch=()=>resolve(r)
              document.body.dataset.heldResponse=String(window.received)
            })
          }
        }""")
        page.fill('[data-task=market] [name=q]','Travel')
        search()
        page.wait_for_selector('body[data-held-response="1"]',state='attached')
        click('#cancelSearch')
        page.wait_for_selector('body:not([aria-busy])')
        page.evaluate('window.resumeSearch()')
        page.evaluate('() => new Promise(resolve => requestAnimationFrame(()=>resolve(true)))')
        assert page.evaluate("window.received")==1
        assert 'canceled' in page.locator('#searchState').inner_text()
        assert page.locator('#deskResults').inner_html()==previous
        page.evaluate("() => {window.fetch=()=>Promise.reject(new Error('offline'))}")
        search()
        page.wait_for_selector('[data-desk=retry]')
        assert page.locator('#deskResults').inner_html()==previous
        page.evaluate("() => {window.fetch=window.originalFetch}")
        click('[data-desk=retry]')
        page.wait_for_selector('body:not([aria-busy])')
        assert page.locator('#deskResults').inner_html()!=previous
        page.fill('[data-task=market] [name=q]','no-occurrence-fixture')
        search()
        click('#deskResults [data-page=library]')
        assert order()==first
        for name in ['library','audience','trends','brands','settings','studio']:
            click('[data-page='+name+']')
            print(name,page.locator('body').inner_text()[:110])
        page.locator('#sprint [name=product]').fill('Travel cup')
        click('#sprint button[type=submit]')
        page.wait_for_selector('#exportDraft')
        with page.expect_download() as dl:click('#exportDraft')
        draft=Path(dl.value.path()).read_text(encoding='utf8')
        assert 'memory' not in json.loads(draft)
        print('draft bytes',len(draft),draft[:115])
        page.screenshot(path=folder+'/draft.png')
        click('#lang')
        page.set_viewport_size({'width':390,'height':844})
        page.screenshot(path=folder+'/mobile.png')
        print('mobile',page.evaluate('document.body.scrollWidth'),page.locator('html').get_attribute('dir'))
        click('[data-page=data]')
        with page.expect_download() as save:click('#backup')
        backup=Path(save.value.path());print('backup',len(json.loads(backup.read_text(encoding='utf8'))['rows']))
        page.locator('#file').set_input_files(backup)
        if page.locator('#rights').count():page.locator('#rights').check()
        click('#replace');click('#confirm')
        page.wait_for_timeout(350)
        print('errors',errors)
        assert not errors
    finally:
        print('last page:',page.locator('body').inner_text()[-330:]);print('browser errors:',errors)
        browser.close();srv.shutdown();worker.join()
