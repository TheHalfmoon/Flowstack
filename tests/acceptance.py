"""Founder's 24 scenarios plus eight CLI checks on one deterministic synthetic ledger.

python -B tests/acceptance.py [evidence-directory]
Writes no application data outside the temporary profile.
"""
import hashlib, json, os, subprocess, sys, tempfile, threading
from pathlib import Path
from urllib.request import Request, urlopen
from playwright.sync_api import sync_playwright
from scenario_fixture import dataset, assert_expected

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app import Store, serve

CASES = [(name,language) for language in ["en","ar"] for name in
         ["diagnose","competitors","ideas","meta_ads"]]

def args(language):
    return dict(language=language,product="Travel mug",brand="Atlas",as_of="2026-12-16")

def child(script, db, *arguments, stdin=None):
    p = subprocess.run([sys.executable,"-B",str(ROOT/script),"--db",str(db),*arguments],
                       input=stdin,capture_output=True,timeout=45)
    if p.returncode:
        raise RuntimeError(p.stderr.decode("utf8","replace"))
    return p.stdout

def stdio(db):
    requests = [dict(id=0,method="initialize",params={"protocolVersion":"2025-06-18",
                 "capabilities":{},"clientInfo":{"name":"Flowstack qualification","version":"2"}}),
                dict(method="notifications/initialized")]
    requests.extend(dict(id=i,method="tools/call",params=dict(name=name,arguments=args(lang)))
                    for i,(name,lang) in enumerate(CASES,1))
    stdin = b"".join(json.dumps(dict(jsonrpc="2.0",**r)).encode()+b"\n" for r in requests)
    replies = [json.loads(s) for s in child("app.py",db,"--stdio",stdin=stdin).splitlines()]
    assert [r["id"] for r in replies] == list(range(9))
    assert replies[0]["result"]["protocolVersion"] == "2025-06-18"
    for r in replies[1:]:
        assert not r["result"]["isError"],r
        yield r["result"]["structuredContent"]

def browser_checks(base, output):
    with sync_playwright() as pw:
        exe = os.environ.get("FLOWSTACK_CHROMIUM")
        if not exe and os.name=="nt":
            binaries = Path(os.environ["LOCALAPPDATA"])/"ms-playwright"
            exe = next(binaries.rglob("chrome-headless-shell.exe"),None)
        browser = pw.chromium.launch(headless=True,executable_path=exe)
        page = browser.new_page(viewport={"width":1440,"height":960},accept_downloads=True)
        page.set_default_timeout(30000)
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("response",lambda r:errors.append(f"{r.status} {r.url}") if r.status>=400 else None)
        page.goto(base+"/")
        page.locator("#side [data-page=studio]").click()
        results=[]
        for name,lang in CASES:
            if lang != page.locator("html").get_attribute("lang"):
                page.locator("#lang").click()
                page.set_viewport_size({"width":390,"height":844})
            assert page.locator("html").get_attribute("dir") == ("rtl" if lang=="ar" else "ltr")
            page.locator(f'#decision input[value="{name}"] + span').click()
            page.locator("#decision [name=product]").fill("Travel mug")
            page.locator("#decision [name=brand]").select_option("Atlas")
            page.locator("#decision [name=as_of]").fill("2026-12-16")
            page.locator("#decision button[type=submit]").click()
            box=page.locator(f'[data-decision="{name}"]')
            box.wait_for()
            assert page.evaluate("document.body.scrollWidth<=window.innerWidth")
            assert not page.locator("#alert").inner_text()
            with page.expect_download() as download:
                box.locator("#decisionDownload").click()
            doc=json.loads(Path(download.value.path()).read_bytes())
            assert doc["arguments"] == args(lang) and doc["name"] == name
            result=doc["response"]
            x,=result["items"]
            visible=box.inner_text()
            if name=="diagnose":
                assert box.locator(".sc-post").count()==3
                assert all(r["experiment"] in visible for r in x["posts"])
            elif name=="competitors":
                assert box.locator(".sc-rank").count()==20
                assert box.locator(".sc-pattern").count()==1
            elif name=="ideas":
                assert box.locator(".sc-idea").count()==5
                assert all(i["opening"] in visible for i in x["concepts"])
                box.locator(".sc-idea summary").first.click()
                assert x["concepts"][0]["shots"][0]["shot"] in box.inner_text()
            else:
                assert box.locator(".sc-ad").count()==3
                assert all(s["line"] in visible for s in x["scripts"])
                assert "2026-12-10" in visible and "2026-12-15" in visible
            ids=box.locator(".sc-evidence [data-citation]").evaluate_all("els=>els.map(e=>e.dataset.citation)")
            assert ids==result["evidence"]
            if output:
                page.locator("body").evaluate("()=>window.scrollTo(0,0)")
                page.screenshot(path=output/f"{name}-{lang}.png",full_page=True)
            box.locator(".sc-evidence summary").click()
            box.locator(".sc-evidence [data-citation]").first.click()
            page.locator("dialog[open]").wait_for()
            page.locator("#close").click()
            results.append(result)
        assert not errors,errors
        browser.close()
        return results

def verify(folder,output=None):
    db=folder/"acceptance.sqlite"
    source=folder/"fictional.json"
    source.write_text(json.dumps(dataset(),ensure_ascii=False),encoding="utf8")
    ingest=json.loads(child("cli.py",db,"ingest",str(source),"--approve"))
    assert ingest["accepted"]==35 and not ingest["rejected"],ingest
    mcp=list(stdio(db))
    with serve(Store(db)) as server:
        worker=threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        base=f"http://127.0.0.1:{server.server_port}"
        try:
            with urlopen(base+"/state",timeout=15) as response:
                state=json.load(response)
            assert state["demo"] and state["total"]==34
            def api(name,arguments):
                body=dict(revision=state["revision"],collection=state["collection"],
                          name=name,arguments=arguments)
                request=Request(base+"/call",json.dumps(body).encode(),{"Content-Type":"application/json"})
                with urlopen(request,timeout=15) as response:
                    return json.load(response)
            results=[]
            cited=set()
            for i,(name,lang) in enumerate(CASES):
                direct=api(name,args(lang))
                cli=json.loads(child("cli.py",db,"call",name,json.dumps(args(lang))))
                assert direct==cli==mcp[i],(name,lang)
                assert_expected(name,direct,lang)
                if lang=="ar":
                    assert direct["evidence"]==results[i-4]["response"]["evidence"]
                cited.update(direct["evidence"])
                results.append(dict(name=name,lang=lang,response=direct))
            for ref in sorted(cited):
                resolved,=api("get_evidence",dict(id=ref))["items"]
                assert resolved["id"]==ref and resolved["url"].startswith("https://")
            browser=browser_checks(base,output)
            for result,rendered in zip(results,browser,strict=True):
                assert result["response"]==rendered
                result.update(verified=["API","MCP","CLI","UI"])
            report=dict(cohort="fictional bilingual observations",tested_surfaces=4,
                        founder_runs=24,extra_cli_runs=8,distinct_citations_resolved=len(cited),
                        input_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),results=results)
            if output:
                (output/"founder-runs.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
            print(json.dumps({k:v for k,v in report.items() if k!="results"}))
        finally:
            server.shutdown()
            worker.join()

if __name__=="__main__":
    if not __debug__:raise RuntimeError("Assertions must be enabled")
    out=Path(sys.argv[1]) if len(sys.argv)>1 else None
    if out:out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        verify(Path(tmp),out)
