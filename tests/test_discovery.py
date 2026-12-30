"""Independent import and projection cases for the new research indexes."""
import datetime as dt
from pathlib import Path
import tempfile,unittest
import discovery as d
from engine import Store
from ledger import normalize,reference
from scenario_fixture import dataset
from test_ledger import submit

class Discovery(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.s=Store(Path(tmp.name)/"test.db")
        self.base=dataset()["observations"][0]
    def put(self,*rows):
        result=submit(self.s,dict(schema="flowstack/2",observations=list(rows)))
        self.assertFalse(result["rejected"])
    def read(self,mode,**a):
        return self.s.request("call",dict(**self.s.request("token"),name="explore",arguments=dict(mode=mode,**a)))["items"]
    def test_identity(self):
        a=dict(self.base,category="Food",category_id="C",brand_id="A",canonical_id="origin",attribution="official",attribution_source="https://verify.example/a")
        b=dict(self.base,id="other",niche="Food",niche_id="N",brand_id="B",views=17)
        self.put(a,b,dict(a,id="copy",attribution="uncertain"),dict(a,id="new",canonical_id="second",views=77,attribution="uncertain"),
                 dict(a,id="old",canonical_id="old",published_at="2026-11-01T00:00:00Z",observed_at="2026-11-02T00:00:00Z"))
        self.assertEqual(self.read("categories")[0]["term_id"],"C")
        self.assertEqual(self.read("niches")[0]["ids"],[reference(b)])
        self.assertEqual({x["company_key"] for x in self.read("companies")},{"id:A","id:B"})
        ranking=self.read("reach",brand_id="A")[0]
        self.assertEqual((ranking["views"],ranking["count"],ranking["excluded_copies"]),(177,2,1))
        self.assertEqual(self.read("official")[0]["ids"],[reference(a)])
        with self.assertRaises(ValueError):normalize(dict(self.base,attribution="official"))
    def test_versions_and_corrections(self):
        a=dict(self.base,format_id="X",format_version="1",format="Old",kind="carousel",media_type="carousel")
        b=dict(a,observed_at="2026-12-02T11:00:00Z",views=109,retired=True)
        c=dict(a,observed_at="2026-12-03T10:00:00Z",views=115,format="New",format_version="2")
        self.put(a,b,c)
        indexed={x["version"]:x for x in self.read("formats")}
        self.assertEqual((indexed["1"]["retired"],indexed["1"]["value"]),(True,"Old"))
        self.assertIn(reference(a),indexed["1"]["ids"])
        self.assertEqual([(x["value"],x["views"]) for x in self.read("daily_metrics")],[("2026-12-03",115),("2026-12-02",109)])
        self.put(dict(self.base,id="reel",media_type="reel"),dict(self.base,id="sequence",media_type="photo_sequence",kind="image"))
        self.assertEqual({x["media_type"] for x in self.read("slideshows")},{"photo_sequence","carousel"})
        with self.assertRaises(ValueError):normalize(dict(a,media_type="reel"))
        with self.assertRaises(ValueError):normalize(dict(a,google_status="ENABLED"))
    def test_hours(self):
        instants=["03-08T06:59:00","03-08T07:00:00","11-01T05:30:00","11-01T06:30:00"]
        self.put(*[dict(self.base,id=str(i),published_at="2026-"+x+"Z",observed_at="2026-"+x+"Z") for i,x in enumerate(instants)])
        result=self.read("publishing_hours",zone="America/New_York")
        self.assertEqual([x["value"] for x in result],["2026-03-08T01:00-05:00","2026-03-08T03:00-04:00",
                         "2026-11-01T01:00-04:00","2026-11-01T01:00-05:00"])
        self.assertEqual(sum(x["count"] for x in result),4)
    def test_rules(self):
        names="question tutorial warning contrast before_after challenge number story myth offer experiment command reveal unknown".split()
        en=["Why now?","How to test","Avoid that","A vs B","Before and after","Challenge","3 ideas","My story","Myth","Save 5","I tested it","Stop now","The secret","An ordinary day"]
        ar=["كيف؟","طريقة العرض","تجنب هذا","هذا مقابل ذاك","قبل وبعد","تحدي اليوم","٣ نقاط","قصتي","خرافة","خصم اليوم","جربت القهوة","شاهد هذا","سر النجاح","يوم عادي"]
        for lang,words in (("en",en),("ar",ar)):
            for name,s in zip(names,words):
                result=d.classify(s)
                self.assertEqual((result["rule"],result["language"]),(name,lang),s)
        self.assertEqual(d.classify("Coffee قهوة")["language"],"mixed")
    def test_movement(self):
        def label(n,prev):
            rows=[dict(platform="X",account=str(i),date="2026-12-12" if i<n else "2026-12-01",id=str(i)) for i in range(n+prev)]
            result=d.momentum(rows,dt.date(2026,12,14))
            self.assertEqual(result["prior"],prev)
            self.assertEqual(len(result["ids"]),n+prev)
            return result["state"]
        self.assertEqual([label(*k) for k in [(1,0),(3,0),(4,2),(12,1)]],["unknown","early","rising","crowded"])
