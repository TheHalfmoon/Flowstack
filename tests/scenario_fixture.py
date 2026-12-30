"""Fictional bilingual acceptance examples. Never use them as live accuracy evidence."""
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
