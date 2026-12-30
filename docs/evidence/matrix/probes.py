"""Replay isolated component checks from the Flowstack V2 source root. No existing workspace is opened."""
from pathlib import Path
from datetime import date
import sys, tempfile, platform, hashlib, json, base64, threading, os, subprocess, re
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import version
from playwright.sync_api import sync_playwright
root = Path.cwd()
sys.path[:0] = [str(root),str(root/"tests")]
from scenario_fixture import dataset
from app import Store, serve
from ledger import reference
from engine import Conflict, encode
from sample import demo
import media

if not __debug__:
    raise RuntimeError("Enable assertions")
results = {}
metadata = {"python":platform.python_version(),"os":platform.platform(),"playwright":version("playwright")}
def note(n,scope,**facts):
    results.setdefault("P%03d"%n,[]).append(dict(assertions="PASS",scope=scope,**facts))

def op(db,name,**args):
    return db.request("call",dict(**db.request("token"),name=name,arguments=args,approve=True))
def items(db,name,**args):
    return op(db,name,**args)["items"]
def fill(db,rows):
    source=encode(dict(schema="flowstack/2",observations=rows)).encode()
    packet=dict(**db.request("token"),bytes=base64.b64encode(source).decode())
    receipt=db.request("preview",packet)["receipt"]
    response=db.request("ingest",dict(**packet,receipt=receipt,confirm=True))
    assert response["accepted"]==len(rows) and not response["rejected"]
def expect_rejection(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("Expected rejection")

def desk(folder):
    rows=dataset()["observations"]
    s=Store(folder/"desk.db")
    fill(s,rows)
    video,ad=reference(rows[0]),reference(rows[-2])
    other=Store(folder/"other.db")
    fill(other,[dict(rows[0],brand="OtherPrivateBranch")])
    for audience in ("Initial","Edited خاص"):
        op(s,"save_brand",brand="Atlas",audience=audience,product="كوب",voice="PrivateVoice")
    reopened=Store(s.file)
    assert items(reopened,"profiles")==[dict(brand="Atlas",audience="Edited خاص",product="كوب",voice="PrivateVoice")]
    assert not items(other,"profiles",brand="Atlas")
    assert "PrivateVoice" not in encode(other.request("state"))
    note(48,"Edit, reopen and look up profile in another local file",profiles=1,second_file_hits=0)
    for ref in (video,video,ad):op(s,"bookmark",id=ref)
    saved=items(Store(s.file),"saved")
    assert len(saved)==2 and {v["id"] for v in saved}=={video,ad}
    for v in saved:
        source,=items(s,"get_evidence",id=v["id"])
        assert source["source"]==v["source"]
    note(49,"Post twice, ad once, reopen and resolve both IDs",saves=3,bookmarks=2)
    op(s,"feedback",message="PrivateMemo")
    backup=encode(s.request("backup",s.request("token")))
    assert "PrivateMemo" in backup and "PrivateVoice" in backup and "OtherPrivateBranch" not in backup
    note(66,"Whole file backup, including private fields of selected file",unrelated_file_hits=0)
    for status in ("tried","won"):op(s,"outcome",format="Walkthrough",status=status)
    preferences=Store(s.file).request("state")["settings"]
    current=preferences["outcomes"]
    assert current=={"Walkthrough":"won"}
    log=preferences["log"]
    assert [x["status"] for x in log]==["tried","won"]
    assert log[0]["revision"]<log[1]["revision"]
    assert all(x["format"]=="Walkthrough" and date.fromisoformat(x["date"]) for x in log)
    assert Store(s.file).request("backup")["settings"]["log"]==log
    note(51,"Dated status history and latest value after reopening",events=log,current=current)
    for lang,hyp,warning,gap in [("en","Hypotheses","Views do not establish sales","Insufficient"),
                                  ("ar","فرضيات","المشاهدات لا تثبت المبيعات","الأدلة لا تكفي")]:
        for brand,count in [("Atlas",4),("Unknown",0)]:
            response=op(s,"sprint",product="Travel mug",language=lang,brand=brand)
            plan,=response["items"]
            assert hyp in plan["status"] and warning in plan["status"]
            assert len(plan["briefs"])==4 and len(set(response["evidence"]))==count
            assert (gap in plan["status"])==(count==0)
            for brief in plan["briefs"]:
                if count:
                    assert brief["source_id"] in response["evidence"] and items(s,"get_evidence",id=brief["source_id"])
                else:assert brief["source_id"] is None
            note(46,"Four hypotheses with sales caution and explicit evidence status",lang=lang,supported=count)
    summary,=items(s,"competitors",brand="Atlas")
    pattern,=summary["patterns"]
    assert pattern["counterexample"]["views"]==50 and len(pattern["examples"])==4
    for ref in pattern["examples"]+[pattern["counterexample"]["id"]]:
        assert items(s,"get_evidence",id=ref)[0]["format"]==pattern["format"]
    control=Store(folder/"control.db")
    fill(control,[dict(r,views={50:100,800:1000}.get(r["views"],r["views"])) for r in rows])
    no_low,=items(control,"competitors")
    assert no_low["patterns"][0]["counterexample"] is None
    note(47,"Same format with and without a below-baseline example",cited_highs=4,weak_views=50,control=None)
    future=Store(folder/"period.db")
    four=[dict(rows[0],id=str(day),published_at=f"2026-11-{day:02}T08:00:00Z",observed_at=f"2026-11-{day:02}T10:00:00Z") for day in [1,14,15,28]]
    fill(future,four)
    now,before=items(future,"history",days=14,through="2026-11-28")
    assert set(now["ids"])==set(map(reference,four[2:])) and set(before["ids"])==set(map(reference,four[:2]))
    note(28,"Inclusive edges of adjacent fortnights",current_ids=2,prior_ids=2)
    bucket,=items(future,"index",group="hour")
    assert bucket["value"]=="08" and bucket["count"]==4
    note(30,"Four 08 UTC publications",utc_hour="08",count=4)
    for lang in ("en","ar"):
        for fmt in ("html","markdown"):
            op(s,"watch",brand="Atlas",action="add")
            data=op(s,"export_report",language=lang,format=fmt)
            output=data["items"][0]["body"]
            assert all(k not in output for k in ["PrivateMemo","PrivateVoice","Edited خاص"])
            assert "Atlas" in output and data["evidence"]
            if fmt=="markdown":
                assert "2026-12-16" in output
                assert all(ref in output.replace("\\_","_") for ref in data["evidence"])
                note(25,"Markdown carries the briefing date and returned reference IDs",language=lang,ids=len(data["evidence"]))
    return s

def populations(folder):
    fixture=dataset()["observations"]
    db=Store(folder/"formats.db")
    rows=[dict(r,format="One") for r in fixture[:4]]
    rows.extend(dict(r,format="Many",account=str(i)) for i,r in enumerate(fixture[4:7]))
    fill(db,rows[:3])
    summary,=items(db,"patterns")
    assert (summary["count"],summary["breadth"])==(3,1)
    assert set(summary["ids"])=={reference(r) for r in rows[:3]}
    assert all(len(items(db,"get_evidence",id=i))==1 for i in summary["ids"])
    note(17,"patterns response and evidence resolution",count=3,breadth=1,resolved=3)
    fill(db,rows[3:])
    order=[(r["count"],r["breadth"]) for r in items(db,"patterns")]
    assert order==[(3,3),(4,1)]
    note(22,"Breadth ordering only. Single account remains listed",counts_and_breadth=order)
    nextdb=Store(folder/"networks.db")
    network=[]
    for name,views in (("X",50),("LinkedIn",200)):
        network.extend(dict(r,platform=name,kind="text",views=(views if i<3 else 400),
                            text="First claim. Second claim.") for i,r in enumerate(fixture[:4]))
    fill(nextdb,network)
    leaders={r["platform"]:r for r in items(nextdb,"market",kind="text") if r["raw_id"]=="clip-04"}
    triples={k:[v["views"],v["baseline"],v["lift"]] for k,v in leaders.items()}
    assert triples=={"X":[400,50,8],"LinkedIn":[400,200,2]}
    for item in leaders.values():
        assert all(items(nextdb,"get_evidence",id=k)[0]["platform"]==item["platform"] for k in item["peers"])
    note(42,"Same handle and raw IDs on two networks",views_baseline_lift=triples)
    fragment,=items(nextdb,"breakdown",id=leaders["X"]["id"])
    assert fragment["opening"]=="First claim." and fragment["body"]==["Second claim."]
    assert not fragment["visual"] and not fragment["audio"]
    note(35,"Text-only split with no media annotations",sentences=2)
    ob=Store(folder/"intent.db")
    feedback=[["How much does it cost?"],["Nice"],[]]
    fill(ob,[dict(fixture[i],account=key,comments=comments) for i,(key,comments) in enumerate(zip(["Interested","Neutral","Silent"],feedback))])
    scores=items(ob,"creators")
    assert [v["account"] for v in scores]==["Interested","Neutral","Silent"]
    assert [v["score"] for v in scores]==[.66667,.33333,None]
    note(45,"Smoothed intent order and missing denominator",scores=[v["score"] for v in scores])
    dup=Store(folder/"message.db")
    fill(dup,[dict(fixture[0],comments=["Too expensive","Too expensive","I am worried"])])
    cluster,=items(dup,"analyze_comments")
    assert cluster["count"]==2 and cluster["occurrences"]==3
    assert {q["text"] for q in cluster["quotes"]}=={"Too expensive","I am worried"}
    assert set(cluster["ids"])=={items(dup,"market")[0]["id"]}
    note(43,"Repeated and distinct objections in one post",counted=2,occurrences=3)
    fill(dup,[dict(fixture[1],comments=["Too expensive"])])
    cluster,=items(dup,"analyze_comments")
    assert cluster["count"]==2 and cluster["occurrences"]==4
    assert set(cluster["ids"])=={r["id"] for r in items(dup,"market")}
    note(43,"Repeated objection across posts, both source IDs retained",counted=2,occurrences=4,posts=2)
    threshold=Store(folder/"threshold.db")
    fill(threshold,[dict(r,views=v) for r,v in zip(fixture,[100,100,100,199,200])])
    at_two,=items(threshold,"market",minimum_lift=2)
    assert at_two["views"]==200 and not at_two["outlier"]
    note(21,"2× view filter versus fixed 3× flag",filtered_views=200,flag=False)
    brands=Store(folder/"export.db")
    collection=fixture+[dict(x,brand="PrivateBranch",account="Elsewhere",hook="HiddenHook",url="https://secret.example/example") for x in fixture[:15]]
    fill(brands,collection)
    op(brands,"feedback",message="PrivateMemo")
    op(brands,"watch",brand="Atlas",action="add")
    hidden={reference(r) for r in collection if r["brand"]=="PrivateBranch"}
    public={reference(r) for r in fixture}
    brief=items(brands,"briefing")
    expected={i for r in brief for i in [r["id"],*r["peers"]]}
    assert expected and expected<=public
    by_id={r["id"]:r for r in items(brands,"market",brand="Atlas")}
    all_ids=expected|{ref for ref,row in by_id.items() if "2026-12-03"<=row["date"]<="2026-12-16"}
    assert len(all_ids)==32
    for lang in ("en","ar"):
        per_format={}
        for fmt in ("html","markdown"):
            record=op(brands,"export_report",language=lang,format=fmt)
            body=record["items"][0]["body"].replace("\\_","_")
            emitted=set(re.findall(r"o_[a-f0-9]{64}",body))
            assert emitted==all_ids and emitted<=public
            assert set(record["evidence"])==all_ids
            entries=re.findall(r"<li>(.*?)</li>",body) if fmt=="html" else [s[2:] for s in body.splitlines() if s.startswith("- ")]
            pairs=set()
            for entry in entries:
                cells=re.sub("<[^>]+>","",entry).split(" · ")
                assert len(cells)==8
                pairs.add((cells[0],cells[5]))
            assert pairs=={(k,by_id[k]["date"]) for k in all_ids}
            dates={d for _,d in pairs}
            per_format[fmt]=pairs
            assert emitted.isdisjoint(hidden) and all(k not in body for k in ["HiddenHook","PrivateBranch","PrivateMemo","secret.example"])
            note(83,"One watched brand, two brands in file, private feedback",format=fmt,lang=lang,brief_ids=len(expected),printed_ids=len(emitted),forbidden_hits=0)
        assert per_format["html"]==per_format["markdown"]
        note(25,"Equal sets of source IDs and fixture dates in HTML and Markdown",lang=lang,ids=len(emitted),dates=sorted(dates))
    watches=Store(folder/"watches.db",examples=True)
    watches.request("replace",dict(**watches.request("token"),confirm=True,data=dict(rows=[],settings=dict(watch=[f"b{i}" for i in range(499)]))))
    token=watches.request("token")
    def attempt(k):
        try:
            watches.request("call",dict(**token,approve=True,name="watch",arguments=dict(action="add",brand=k)))
            return 1
        except Conflict:return 0
    with ThreadPoolExecutor(2) as threads:assert sum(threads.map(attempt,["left","right"]))==1
    expect_rejection(lambda:op(watches,"watch",brand="over",action="add"))
    assert len(items(watches,"watch",action="add",brand="b1"))==500
    note(52,"Fixed settings ceiling. Two clients share a revision then retry an existing brand",limit=500,persisted=500)

def browser(folder,db):
    with serve(db) as srv,sync_playwright() as pw:
        thread=threading.Thread(target=srv.serve_forever,daemon=True)
        thread.start()
        url=f"http://127.0.0.1:{srv.server_port}/"
        exe=os.getenv("FLOWSTACK_CHROMIUM")
        if not exe and os.name=="nt":
            exe=next((Path(os.environ["LOCALAPPDATA"])/"ms-playwright").rglob("chrome-headless-shell.exe"),None)
        br=pw.chromium.launch(headless=True,executable_path=exe)
        metadata["browser"]=br.version
        page=br.new_page(viewport={"width":1440,"height":960})
        page.set_default_timeout(5000)
        errors=[];network=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        def filter_request(route):
            network.append(route.request.url)
            if route.request.url.startswith(url):route.continue_()
            else:route.abort()
        page.route("**/*",filter_request)
        def wait():
            page.wait_for_selector("#side nav button")
            page.wait_for_selector("body:not([aria-busy])")
        def nav(k):
            page.locator(f"#side [data-page={k}]").click();wait()
        def load():
            page.goto(url);wait()
        def submit(selector):
            page.locator(selector+" button[type=submit]").click();wait()
        def dialog(ref):
            nav("library")
            page.locator("#filter input[name=q]").fill(ref);submit("#filter")
            count=len(network)
            page.locator(f'#results [data-id="{ref}"]').click();wait()
            value=page.locator("#dialog").inner_text()
            page.locator("#close").click()
            assert len(network)==count
            return value
        try:
            expected=dict(home="Your briefing",library="Evidence library",trends="Topic trends",audience="Audience signals",brands="Brand watch",studio="Creative studio",settings="Workspace memory",data="Data & backup")
            for target,heading in expected.items():
                load()
                for j in range(12):
                    page.keyboard.press("Tab")
                    if page.locator(f"#side [data-page={target}]:focus").count():break
                else:raise AssertionError(target)
                page.keyboard.press("Enter");wait()
                assert page.locator("main h1").inner_text()==heading and page.locator("main:focus").count()==1
            note(1,"Tab and Enter, page headings and main focus",pages=list(expected))
            nav("library")
            page.locator('[data-task=market] input[name=q]').fill("   ")
            before_count=len(network)
            submit('[data-task=market]')
            assert len(network)==before_count
            page.locator('[data-task=market] input[name=q]').fill("  هل  ")
            with page.expect_response(url+"call") as resp:submit('[data-task=market]')
            assert resp.value.json()["total"]==30 and resp.value.request.post_data_json["arguments"]["q"]=="هل"
            assert len(network)==before_count+1
            assert page.locator("#deskResults").is_visible() and "30" in page.locator("#deskResults").inner_text()
            note(2,"Blank rejected and Arabic query trimmed",blank_requests=0,valid_requests=1,results=30)
            nav("brands")
            before=db.request("token")
            page.locator('[data-brand="Atlas"]').first.click();wait()
            assert db.request("token")==before and not db.request("state")["settings"]["watch"]
            nav("brands");page.locator('[data-watch="Atlas"]').click();wait()
            assert db.request("state")["settings"]["watch"]==["Atlas"]
            note(3,"Local View and Follow controls",view_added=0,follow_added=1)
            row=dataset()["observations"][0]
            text=dialog(reference(row))
            assert all(row[field] in text for field in ("account","platform","observed_at","url"))
            assert "Unscored" in text
            note(19,"Original URL text, handle, network and timestamp displayed without requests",new_requests=0)
            nav("studio");page.locator("#lang").click();wait()
            slides=["أول Mug","الثاني Cup","آخر Lid"]
            def save(lines):
                form=page.locator("[data-task=save_deck]")
                form.locator("[name=title]").fill("Deck")
                form.locator("textarea").fill("\n".join(lines))
                submit("[data-task=save_deck]")
            save(slides)
            page.locator("[data-desk=deck]").click();wait()
            slides.reverse();save(slides)
            load();nav("studio")
            page.locator("[data-desk=deck]").click();wait()
            box=page.locator("[data-task=save_deck] textarea")
            assert box.is_editable() and box.input_value().splitlines()==slides
            assert box.evaluate("(e)=>getComputedStyle(e).direction")=="rtl"
            with page.expect_download() as dl:page.locator("[data-desk=slides]").click()
            html=dl.value.path().read_text(encoding="utf8")
            assert 'dir="rtl"' in html and re.findall(r"<h1><bdi>(.*?)</bdi></h1>",html)==slides
            note(71,"Reorder mixed-script text by line, reopen and export HTML in Arabic mode",slides=3,order="reversed",rtl=True)
            page.locator("#lang").click();wait()
            db.request("demo",dict(**db.request("token"),confirm=True))
            load()
            assert "11.08×" in dialog("P1-10") and "Question" in dialog("P1-10")
            assert "Unscored" in dialog("P1-01")
            zeros=[dict(x,views=0) for x in demo()[:4]]
            db.request("replace",dict(**db.request("token"),confirm=True,data=dict(rows=zeros)))
            load()
            assert "Unscored" in dialog("P1-04")
            note(18,"Rendered opening family and lift. Unknown and zero reference samples unscored",family="Question",lift="11.08×",unscored=2)
            assert not errors and all(u.startswith(url) for u in network)
        finally:
            br.close();srv.shutdown();thread.join()

def clips(folder):
    metadata["ffmpeg"]=media.run("ffmpeg","-version").decode().splitlines()[0]
    for duration in (2,6):
        source=folder/f"source{duration}.mp4";preview=folder/f"opening{duration}.mp4"
        args=["ffmpeg","-nostdin","-v","error","-n"]
        for color in ["white","black","white"][:duration//2]:
            args+=["-f","lavfi","-i",f"color={color}:s=160x90:r=20:d=2"]
        subprocess.run(args+["-filter_complex",f"concat=n={duration//2}:v=1:a=0[v]","-map","[v]","-c:v","libx264",str(source)],check=True,timeout=30)
        report=media.analyze(source,opening=preview,observation="obs",transcript=[dict(start=0,end=1,text="Start")])
        length=float(media.run("ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(preview)))
        assert length==min(3,duration)
        note(36,"Silent opening extraction",source_s=duration,opening_s=length)
        if duration==6:
            assert [(s["start"],s["end"]) for s in report["shots"]]==[(0,2),(2,4),(4,6)]
            expect_rejection(lambda:media.analyze(source,transcript=[dict(start=5.9,end=6.1,text="late")]))
            note(34,"Bounded six-second clip, out-of-range transcript rejected",intervals=[[0,2],[2,4],[4,6]])

def hashes():
    inputs=[*root.glob("*.py"),*root.glob("*.js"),*root.glob("*.css"),root/"index.html",root/"tests/scenario_fixture.py",root/"docs/flowstack/deep-rea/mcp-contracts.json"]
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(inputs)}
if __name__=="__main__":
    files=hashes()
    with tempfile.TemporaryDirectory() as scratch:
        folder=Path(scratch)
        desk(folder)
        populations(folder)
        browser_db=Store(folder/"browser.db");fill(browser_db,dataset()["observations"])
        browser(folder,browser_db)
        clips(folder)
    assert files==hashes(),"Source changed during run. Repeat."
    summary=dict(scope="Synthetic only. PASS applies to stated assertions, including observed gaps.",environment=metadata,inputs=files,
                 probe_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),components=dict(sorted(results.items())))
    output=Path(sys.argv[1])
    with output.open("x",encoding="utf-8") as file:json.dump(summary,file,ensure_ascii=False,indent=2)
    print("Checked",len(results),"components",sum(map(len,results.values())),"observations")
