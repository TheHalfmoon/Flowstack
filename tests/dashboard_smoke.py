from pathlib import Path
from playwright.sync_api import sync_playwright
import sys,json
d=Path(__file__).resolve().parents[1]/'docs/flowstack/deep-rea'
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True,executable_path=__import__('os').environ.get('FLOWSTACK_CHROMIUM'))
    page=browser.new_page(viewport={'width':1370,'height':930})
    page.set_default_timeout(4000);errors=[]
    page.on('pageerror',lambda err:errors.append(str(err)))
    page.goto((d/'REA-41-Dashboard.html').as_uri())
    page.wait_for_selector('.hero')
    page.screenshot()
    for k,n in [(1,43),(2,83),(3,18),(4,21),(5,83),(7,9)]:
        page.locator(f'nav button[data-go="{k}"]').click()
        page.wait_for_selector(f'nav button[data-go="{k}"][aria-selected=true]')
        assert page.locator('#count').text_content()==f"{n} results",(k,page.locator('#count').text_content())
        if k==1:
            page.locator('#list button').first.click()
            page.wait_for_selector('article')
            assert 'Executive' in page.locator('article h1').first.text_content()
        else:
            page.locator('summary').first.click()
            assert page.locator('details[open] dd').count()
        if k==2:
            page.select_option('.filters select','Classic deferred')
            assert page.locator('details').count()==7
        if k==5:
            page.fill('input','S001')
            assert page.locator('details').count()>=1
    page.locator('nav button[data-go="6"]').click()
    page.select_option('#scenario','high')
    assert '2,170,002.53' in page.locator('#numbers').text_content()
    page.locator('nav button[data-go="8"]').click()
    page.locator('button[data-node="accounts"]').click()
    assert page.locator('#entity').input_value()=='accounts'
    page.set_viewport_size(dict(width=390,height=840))
    page.locator('nav button[data-go="0"]').click()
    page.wait_for_selector('.hero')
    assert page.evaluate('document.body.scrollWidth')==390
    print('dashboard passed',errors)
    assert not errors
    browser.close()
