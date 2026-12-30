"""Drive every registered operation via SDK stdio, real HTTP and an independent CLI process."""
import argparse,asyncio,base64,hashlib,json,os,subprocess,sys,tempfile,threading
from pathlib import Path
from urllib.request import Request,urlopen
from importlib.metadata import version
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from engine import Store,encode,TOOLS
from app import serve
from operations import ALIASES
from scenario_fixture import dataset
from test_media import _record

def seed(path):
    s=Store(path)
    d=dataset()
    d["observations"].append(dict(d["observations"][0],account="other",brand="Nova"))
    body=dict(**s.request("token"),bytes=base64.b64encode(encode(d).encode()).decode())
    plan=s.request("preview",body)
    assert plan["accepted"]==36,plan
    s.request("ingest",dict(**body,confirm=True,receipt=plan["receipt"]))
    return s

def cases(row,ad):
    key=row["id"];hit={"id":key};brand={"brand":"Atlas"};product={"product":"Cup","language":"ar"}
    two={"brands":["Atlas","Nova"]}
    args=dict(post=dict(post_id=key),format=dict(format=row["format"]),hook=dict(hook=row["hook"]),compare=two,
              watch=dict(action="add",**brand),memory=dict(action="save",key="audience",value="Travel"),
              outcome=dict(format="Comparison",status="tested"),feedback=dict(message="local note"),snapshot=brand,
              sprint=product,get_evidence=hit,save_brand=dict(**brand,product="Cup",audience="Travel"),bookmark=hit,
              remove_bookmark=hit,review_delivery=dict(command='{"action":"preview","payload":{"kind":"feedback","message":"Desk test"}}'),
              simulate_delivery=dict(command='{"action":"preference","account":"test","stream":"weekly","enabled":true,"approved":true}'),
              archive_month=dict(month="2026-12"),report_editions=dict(month="2026-12"),explore=dict(mode="reach"),market=dict(q="هل",limit=3),index=dict(group="hour"),history=dict(through="2026-12-16"),
              timeline=dict(id=ad),discover_competitors=brand,compare_competitors=two,creator_fit=dict(query="Travel"),
              watch_limit=dict(limit=42),public_lookup=dict(method="get_brand_snapshot",brand="Sage",limit=99),
              research_ads=dict(provider="meta",language="ar"),analyze_ad=dict(id=ad),explain_recommendation=hit,breakdown=hit,analyze_video=dict(**hit,shot=2),
              generate_creative_brief=product,generate_content_calendar=product,generate_campaign=product,
              record_test=dict(**hit,campaign="Mugs",variant="A",hypothesis="Open quickly",metric="click",successes=2,trials=10,date="2026-12-10"),
              save_template=dict(title="Demo",pattern="Try {{product}} for {{audience}}"),
              fill_template=dict(title="Demo",product="Coffee",audience="Students"),
              save_deck=dict(**hit,title="Mug",slides="أولاً\nثانياً"),export_report=dict(language="ar"),
              create_postral_draft=dict(**hit,postral_brand="test",account="threads",body="تجربة"))
    order=[t["name"] for t in TOOLS if t["name"]!="remove_bookmark"]+["remove_bookmark"]
    return [(name,args.get(ALIASES.get(name,name),{})) for name in order]

def facts(name,r):
    items=r["items"]
    assert items,(name,r)
    x=items[0]
    if name in ("archive_month","report_editions"):assert x["number"]==1 and x["count"]>=30
    if name=="watch_alerts":assert x["brand"]=="Atlas"
    if name=="explore":assert x["days"]==30 and x["measured"]>=1
    if name=="market":assert r["total"]==31 and len(items)==3 and r["next_offset"]==3
    if name=="history":assert sum(i["count"] for i in items)>0
    if name=="compare_campaigns":assert x["rate"]==0.2
    if name=="fill_template":assert x["text"]=="Try Coffee for Students"
    if name=="save_deck":assert len(x["slides"].splitlines())==2
    if name=="analyze_comments":assert any(z["text"]=="كم السعر؟" for q in items for z in q["quotes"])
    if name=="analyze_video":assert x["spoken"]==["cup"] and x["opening_timeline"]["duration"]==3
    if name in ("review_delivery","simulate_delivery"):assert x["simulated"] is True
    if name=="watch_limit":assert x["limit"]==42
    if name=="public_lookup":
        assert x["status"]=="synthetic" and len(x["items"])==8 and not r["evidence"] and all(z["brand"]=="Sage" for z in x["items"])
    if name=="research_ads":assert x["provider"]=="meta" and x["profitability"] is None and len(x["evidence"])>=1
    if name=="analyze_ad":assert x["days"]==6 and x["profitability"] is None
    if name=="discover_competitors":assert x["brand"]=="Nova"
    if name=="timeline":assert len(items)==2
    if name=="export_report":assert "موجز" in x["body"]
    if name=="generate_campaign":assert len(x["variants"])==2
    if name=="generate_content_calendar":assert len(x["concepts"])==5
    if name=="explain_recommendation":assert x["lift"]==4 and len(x["peers"])==12
    if name=="remove_bookmark":assert x["removed"]
    if name=="create_postral_draft":
        assert x["approval"]=="pending" and x["draft"]["op"]=="draft"
        x["draft"].pop("id")
    return r

async def check(tmp,installed):
    from mcp import ClientSession,StdioServerParameters
    from mcp.client.stdio import stdio_client
    one=seed(tmp/"m.db");two=seed(tmp/"a.db");three=seed(tmp/"c.db")
    rows=one.request("state")["rows"];leader=rows[0]
    ad=next(x for x in rows if x["raw_id"]=="bounded")
    obs=set(row["id"] for row in rows)|{ad["first_id"]}
    (tmp/(hashlib.sha256(leader["id"].encode()).hexdigest()+".json")).write_text(encode(dict(_record(),observation=leader["id"])),encoding="utf8")
    os.environ["FLOWSTACK_MEDIA"]=str(tmp)
    mcp=[sys.executable,"-B",str(root/"app.py"),"--stdio"]
    cli=[sys.executable,"-B",str(root/"cli.py")]
    if installed:
        mcp=[str(installed/"Flowstack-MCP.exe")];cli=[str(installed/"Flowstack-CLI.exe")]
    server=StdioServerParameters(command=mcp[0],args=[*mcp[1:],"--db",one.file,"--allow-writes"],env=dict(os.environ))
    metrics={}
    with serve(two) as srv:
        worker=threading.Thread(target=srv.serve_forever,daemon=True);worker.start()
        try:
            async with stdio_client(server) as channels,ClientSession(*channels) as session:
                init=await session.initialize()
                registered={t.name for t in (await session.list_tools()).tools}
                assert len((await session.list_resources()).resources)==1
                for name,args in cases(leader,ad["id"]):
                    answer=await session.call_tool(name,args)
                    assert not answer.isError,(name,answer.content)
                    actual=facts(name,answer.structuredContent)
                    assert set(actual["evidence"])<=obs,name
                    body=dict(name=name,arguments=args,approve=True,**two.request("token"))
                    req=Request(f"http://127.0.0.1:{srv.server_port}/call",data=encode(body).encode(),headers={"Content-Type":"application/json"})
                    with urlopen(req,timeout=12) as response:http=facts(name,json.load(response))
                    out=subprocess.run([*cli,"--db",three.file,"call",name,"-","--approve"],input=encode(args).encode(),capture_output=True,timeout=15)
                    assert out.returncode==0,(name,out.stderr)
                    terminal=facts(name,json.loads(out.stdout))
                    assert actual==http==terminal,(name,"divergent clients")
                    metrics[name]={"items":len(actual["items"]),"citations":len(actual["evidence"])}
                assert set(metrics)==registered
                bad=await session.call_tool("research",{"limit":-1})
                assert bad.isError
                page=await session.call_tool("market",{"q":"هل","offset":3,"limit":3})
                assert page.structuredContent["next_offset"]==6
                assert one.request("backup")["settings"]==two.request("backup")["settings"]==three.request("backup")["settings"]
                assert one.request("state")["settings"]["watch"]==["Atlas"]
        finally:srv.shutdown();worker.join()
    return dict(sdk=version("mcp"),protocol=init.protocolVersion,packaged_mcp_cli=bool(installed),http="local source",
                calls_per_surface=len(metrics),operations=metrics,synthetic=True,errors_and_page=True,uuid_ignored="draft ID")
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("output",type=Path);parser.add_argument("--installed",type=Path)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as f:summary=asyncio.run(check(Path(f),args.installed.resolve() if args.installed else None))
    args.output.write_text(json.dumps(summary,indent=2),encoding="utf8")
    print("All clients agreed on",summary["calls_per_surface"],"operations")
