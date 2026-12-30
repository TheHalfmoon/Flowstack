"""Regression tests for component checks P025, P043 and P051."""
import tempfile,unittest
from pathlib import Path
from engine import Store
from test_ledger import submit
from scenario_fixture import dataset

class Records(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.s=Store(Path(tmp.name)/"test.db")
        doc=dataset()
        doc["observations"][0]["comments"]=["Too expensive","Too expensive","Too much"]
        submit(self.s,doc)
    def call(self,name,**args):return self.s.request("call",dict(**self.s.request("token"),name=name,arguments=args,approve=True))
    def test_report_ids(self):
        for language in ("en","ar"):
            html,md=[self.call("export_report",language=language,format=f) for f in ("html","markdown")]
            self.assertEqual(html["evidence"],md["evidence"])
            self.assertGreater(len(md["evidence"]),12)
            index={r["id"]:r for r in self.s.request("state")["rows"]}
            for result in (html,md):
                for ref in result["evidence"]:
                    self.assertIn(ref,result["items"][0]["body"])
                    if ref in index:self.assertIn(index[ref]["date"],result["items"][0]["body"])
    def test_report_field_scope(self):
        for brand in ("Atlas","Other"):self.call("watch",action="add",brand=brand)
        self.call("memory",action="save",key="audience",value="PRIVATE_NOTE")
        row=dict(dataset()["observations"][0],brand="Other",account="unrelated",id="other-example")
        submit(self.s,dict(schema="flowstack/2",observations=[row]))
        before=self.s.request("token")
        for lang in ("en","ar"):
            results=[self.call("export_report",language=lang,format=f,only_brand="Atlas") for f in ("html","markdown")]
            self.assertEqual(results[0]["evidence"],results[1]["evidence"])
            for result in results:
                body=result["items"][0]["body"]
                self.assertIn("Atlas",body)
                for secret in ("Other","unrelated","PRIVATE_NOTE"):self.assertNotIn(secret,body)
            self.assertIn("| Atlas |",results[1]["items"][0]["body"])
        with self.assertRaises(ValueError):self.call("export_report",only_brand="Not watched")
        self.assertEqual(before,self.s.request("token"))

    def test_report_markup(self):
        row=dict(dataset()["observations"][0],brand="A|B <s>",account="third",id="markup")
        submit(self.s,dict(schema="flowstack/2",observations=[row]))
        result=self.call("export_report",only_brand="A|B <s>")["items"][0]["body"]
        self.assertIn(r"| A\|B &lt;s&gt; |",result)
        self.assertNotIn("<s>",result)

    def test_deck_direction(self):
        key=self.s.request("state")["rows"][0]["id"]
        self.call("save_deck",id=key,title="إعلان",direction="rtl",slides="مرحبًا\nCoffee")
        self.assertEqual(self.call("decks")["items"][0]["direction"],"rtl")
        with self.assertRaises(ValueError):
            self.call("save_deck",id=key,title="Test",direction="down",slides="a\nb")

    def test_saved_pair(self):
        observations=self.s.request("state")["rows"]
        post=next(x for x in observations if x["kind"]=="video")
        ad=next(x for x in observations if x["kind"]=="ad")
        for r in (post,post,ad):
            self.call("bookmark",id=r["id"])
        self.s=Store(self.s.file)
        result=self.call("saved")
        self.assertCountEqual([v["id"] for v in result["items"]],[post["id"],ad["id"]])
        self.assertCountEqual(result["evidence"],[post["id"],ad["id"]])
        for r in (post,ad):
            item,=self.call("get_evidence",id=r["id"])["items"]
            self.assertEqual((item["source"],item["date"]),(r["source"],r["date"]))
    def test_repeats(self):
        result=next(x for x in self.call("analyze_comments")["items"] if x["label"]=="objection")
        self.assertEqual((result["count"],result["occurrences"],len(result["quotes"])),(2,3,2))
    def test_log(self):
        for status in ("tested","won"):self.call("outcome",format="Demo",status=status)
        prefs=Store(self.s.file).request("state")["settings"]
        self.assertEqual(prefs["outcomes"]["Demo"],"won")
        self.assertEqual([(x["status"],x["revision"]) for x in prefs["log"]],[("tested",3),("won",4)])
