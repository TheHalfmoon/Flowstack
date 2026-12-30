"""Independent boundaries for source attribution, exact thresholds and research cohorts."""
from pathlib import Path
import tempfile,unittest
from scenario_fixture import dataset
from test_ledger import submit
from engine import Store

class ResearchFilters(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db=Store(Path(tmp.name)/"observations.db")
        self.rows=dataset()["observations"][:8]
    def load(self,rows):
        r=submit(self.db,dict(schema="flowstack/2",observations=rows))
        self.assertEqual(r["rejected"],[])
    def call(self,name,**args):
        return self.db.request("call",dict(**self.db.request("token"),name=name,arguments=args))["items"]

    def test_metric_boundaries(self):
        self.load([dict(r,kind="carousel",views=v,likes=l) for r,v,l in
                   zip(self.rows,[100000]*3+[199999,200000],[100]*3+[200,199])])
        self.assertEqual([x["raw_id"] for x in self.call("market",minimum_lift=2)],["clip-05"])
        self.assertEqual([x["raw_id"] for x in self.call("market",metric="views",minimum_lift=2)],["clip-05"])
        hit,=self.call("market",metric="likes",minimum_lift=2)
        self.assertEqual((hit["raw_id"],hit["metric_lift"],hit["metric_baseline"]),("clip-04",2,100))
        self.assertEqual(len(hit["metric_peers"]),3)
        self.assertFalse(hit["outlier"])
        self.assertIsNone(self.call("market",metric="likes")[-1]["metric_lift"])
        with self.assertRaises(ValueError):self.call("market",metric="likes",kind="video")

    def test_independent_offer_and_breadth(self):
        rows=[dict(r,kind="ad",format="Solo",offer="Local") for r in self.rows[:4]]
        rows.extend(dict(r,kind="ad",account=str(i),format="Across",offer="Digital",brand="Nova") for i,r in enumerate(self.rows[4:7]))
        self.load(rows)
        self.assertEqual([(x["rank"],x["value"],x["accounts"]) for x in self.call("index",group="format",min_accounts=3)],[(1,"Across",3)])
        self.assertEqual(len(self.call("market",topic=rows[0]["topic"])),7)
        self.assertEqual([x["count"] for x in self.call("index",group="offer")],[4,3])
        both={x["brand"]:x for x in self.call("compare_competitors",brands=["Atlas","Nova"])}
        self.assertEqual(set(both),{"Atlas","Nova"})
        for b,offer,n in [("Atlas","Local",4),("Nova","Digital",3)]:
            hits=self.call("market",offer=offer)
            self.assertEqual(len(hits),n)
            info=both[b]
            self.assertEqual({(x["raw_id"],x["hook"]) for x in hits},{(x["id"],x["hook"]) for x in rows if x["offer"]==offer})
            self.assertEqual({(x["id"],x["account"],x["date"]) for x in hits},
                             {(x["id"],x["account"],x["date"]) for x in info["sources"]})
            self.assertEqual(set(info["ids"]),{x["id"] for x in hits})

    def test_text_and_quotes(self):
        raw="  ٣ أيام.\n  Two sizes!  "
        row=dict(self.rows[0],kind="text",text=raw.strip(),comments=["  How much?  ".strip()])
        self.load([row])
        key=self.db.request("state")["rows"][0]["id"]
        post,=self.call("breakdown",id=key)
        self.assertEqual([row["text"][s["start"]:s["end"]] for s in post["spans"]],["٣ أيام.","Two sizes!"])
        self.assertIsNone(post["visual"])
        self.assertIsNone(post["audio"])
        group,=self.call("analyze_comments",id=key,language="ar")
        self.assertEqual(group["quotes"],[{"text":"How much?","source":"comment","id":key}])
        self.assertEqual(set(group["suggestions"][0]),{"draft","quote_index"})
        self.assertIn("؟",group["suggestions"][0]["draft"])
        creator,=self.call("creators")
        self.assertEqual(creator["measure"],"comment_purchase_intent")
        self.assertIsNone(creator["confirmed_sales"])

    def test_templates(self):
        def put(pattern):
            return self.db.request("call",dict(**self.db.request("token"),approve=True,name="save_template",
                                               arguments=dict(title="One",pattern=pattern)))
        with self.assertRaises(ValueError):put("{{bad}}")
        put("{{product}} for {{audience}}")
        with self.assertRaises(ValueError):self.call("fill_template",title="One",product="Tea")
        with self.assertRaises(ValueError):self.call("fill_template",title="One",product="Tea",audience="{{topic}}")
        result,=self.call("fill_template",title="One",product="Tea",audience="مسافرون")
        self.assertEqual(result["text"],"Tea for مسافرون")
        put("{{audience}}؟")
        edited,=self.call("fill_template",title="One",audience="مسافرون")
        self.assertEqual(edited["text"],"مسافرون؟")

    def test_windows(self):
        rows=[dict(r,topic="كوب",views=400 if i==4 else 100) for i,r in enumerate(self.rows)]
        self.load(rows+[dict(rows[4],id="other",topic="كوب شاي",account="other")])
        cur,prev=self.call("history",through="2026-12-09",days=7,niche="كوب")
        self.assertEqual((cur["accounts"],cur["count"],cur["outliers"],cur["formats"]),(1,6,1,1))
        self.assertEqual((prev["count"],prev["end"],cur["start"]),(2,"2026-12-02","2026-12-03"))
        self.assertEqual([v["coverage"] for v in cur["coverage"]],["partial"]*6+["unknown"])
        self.assertEqual(len(set(cur["ids"]+prev["ids"])),8)
        self.assertEqual(sum(x["count"] for x in self.call("history",through="2026-12-09",format="absent")),0)
