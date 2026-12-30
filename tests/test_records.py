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
    def test_repeats(self):
        result=next(x for x in self.call("analyze_comments")["items"] if x["label"]=="objection")
        self.assertEqual((result["count"],result["occurrences"],len(result["quotes"])),(2,3,2))
    def test_log(self):
        for status in ("tested","won"):self.call("outcome",format="Demo",status=status)
        prefs=Store(self.s.file).request("state")["settings"]
        self.assertEqual(prefs["outcomes"]["Demo"],"won")
        self.assertEqual([(x["status"],x["revision"]) for x in prefs["log"]],[("tested",3),("won",4)])
