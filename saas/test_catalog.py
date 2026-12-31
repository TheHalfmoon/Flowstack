"""Hosted manifest regression. Cases and field assertions from tests/clients.py.
The synthetic records mirror tests/scenario_fixture.py. Never qualify provider coverage here.
"""
import ledger
from engine import TOOLS
from operations import ALIASES

HELD = {"analyze_video", "watch_limit", "simulate_delivery", "review_delivery",
        "public_lookup", "archive_month", "report_editions", "watch_alerts"}

def dataset():
    rows = []
    for account, typical, tail, hour in (("north", 100, (50, 300, 400), 8),
                                         ("south", 1000, (800, 1200, 2200), 15)):
        for day, views in enumerate([typical]*12 + list(tail), 1):
            stamp = f"2026-12-{day:02d}T{hour:02d}:00:00Z"
            observed = f"2026-12-{day+1:02d}T{hour:02d}:00:00Z"
            rows.append(dict(id=f"clip-{day:02d}", account=account, platform="Reels",
                             brand="Atlas", kind="video", topic="Travel mug كوب",
                             format="Walkthrough", hook=f"هل يناسبك هذا الكوب؟ Mug {day}",
                             published_at=stamp, observed_at=observed, views=views,
                             comments=["كم السعر؟", "Will the lid fit?"] if day >= 13 else [],
                             source=f"https://{account}.example/research",
                             url=f"https://{account}.example/clips/{day}"))
    for key, published, observed in (("known", 6, 16), ("bounded", None, 10),
                                      ("bounded", None, 15), ("single", None, 14),
                                      ("elsewhere", 1, 16)):
        rows.append(dict(id=key, account="Atlas-M", platform="Meta" if key != "elsewhere" else "TikTok",
                         brand="Atlas", kind="ad", topic="Travel mug", format="Comparison",
                         hook="Two mugs, one question", views=None,
                         published_at=f"2026-12-{published:02d}T10:00:00Z" if published else None,
                         observed_at=f"2026-12-{observed:02d}T10:00:00Z",
                         source="https://ads.example/export", url=f"https://ads.example/{key}"))
    return {"schema":"flowstack/2","observations":rows}

def assert_expected(case, result, lang):
    """Hand-calculated facts from the fixture, independent of the production scorer."""
    x, = result["items"]
    assert x["language"] == lang and x["latest"] == "2026-12-16" and not x["stale"]
    assert x["coverage"] == (3 if case == "meta_ads" else 30)
    assert not x["insufficient"] and not x["legacy"]
    assert result["as_of"] == "2026-12-16"
    evidence = set(result["evidence"])
    assert evidence and len(evidence) == len(result["evidence"])
    if case == "diagnose":
        assert [(p["account"], p["raw_id"], p["views"], p["baseline"], p["lift"])
                for p in x["posts"]] == [
                    ("south","clip-15",2200,1000,2.2), ("north","clip-15",400,100,4),
                    ("south","clip-14",1200,1000,1.2)]
        assert all(p["age_day"] == 1 and p["prior_days"] == 12 and p["uncertainty"] and
                   p["id"] in evidence and set(p["peers"]) <= evidence for p in x["posts"])
        assert len({p["experiment"] for p in x["posts"]}) == 3
    elif case == "competitors":
        assert x["scored"] == 24 and x["missing"] == 6
        assert len(x["relative"]) == len(x["raw"]) == 10
        assert [p["views"] for p in x["raw"][:2]] == [2200,1200]
        assert [p["lift"] for p in x["relative"][:4]] == [4,3,2.2,1.2]
        assert x["patterns"][0]["count"] == 4
        counter = x["patterns"][0]["counterexample"]
        assert counter["views"] == 50 and counter["id"] in evidence
    elif case == "ideas":
        concepts = x["concepts"]
        assert [i["shoot_on"] for i in concepts] == [f"2026-12-{d}" for d in range(17,22)]
        assert len({i["opening"] for i in concepts}) == 5
        assert all(len(i["shots"]) >= 3 and i["evidence"]["id"] in evidence and
                   i["evidence"]["observed_at"] and not i["hypothesis"] for i in concepts)
    elif case == "meta_ads":
        assert [(ad["raw_id"],ad["days"],ad["known_start"]) for ad in x["ads"]] == [
            ("known",11,True),("bounded",6,False),("single",1,False)]
        assert x["ads"][1]["first_id"] in evidence and len(evidence) == 4
        assert len(set(s["line"] for s in x["scripts"])) == 3
        assert set(s["source_id"] for s in x["scripts"]) <= evidence
    else:
        raise AssertionError(case)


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


def catalog_inputs():
    events = dataset()["observations"]
    events.append(dict(events[0], account="other", brand="Nova"))
    rows = ledger.project([ledger.normalize(r) for r in events])
    ad = next(x for x in rows if x["raw_id"] == "bounded")
    return events, cases(rows[0], ad["id"])
