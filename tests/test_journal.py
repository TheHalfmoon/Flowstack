"""Check closed-month backfill, restoration, watch receipts and approval."""
import tempfile,unittest
from pathlib import Path
from engine import Store
from test_ledger import submit
from scenario_fixture import dataset

class Journal(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.s=Store(self.root/"active.db")
        self.row=dict(dataset()["observations"][0],published_at="2025-01-05T09:00:00Z",observed_at="2025-01-06T09:00:00Z")
        self.add(self.row)
    def add(self,*data):submit(self.s,{"schema":"flowstack/2","observations":list(data)})
    def run_op(self,op,**a):
        return self.s.request("call",dict(**self.s.request("token"),name=op,arguments=a,approve=True))["items"]
    def test_editions(self):
        first,=self.run_op("archive_month",month="2025-01")
        self.assertTrue(first["closed"])
        self.add(dict(self.row,id="late",observed_at="2025-04-05T12:00:00Z"))
        for _ in range(2):
            second,=self.run_op("archive_month",month="2025-01",language="ar")
            self.assertEqual(second["number"],2)
            self.assertIn("منقح",second["notice"])
        self.assertEqual(len(self.run_op("report_editions")),2)
        self.assertEqual(self.run_op("report_editions",citation=first["citation"]),[first])
        snapshot=self.s.request("backup")
        self.s=Store(self.root/"restored.db")
        submit(self.s,snapshot)
        self.assertEqual(self.run_op("report_editions",citation=first["citation"]),[first])
        snapshot["journal"]["editions"][0]["data"][0]["views"]=1
        with self.assertRaises(ValueError):submit(self.s,snapshot)
        self.assertEqual(len(self.run_op("report_editions")),2)
    def test_alerts(self):
        self.add(dict(self.row,id="unwatched",brand="Nova"))
        self.run_op("watch",action="add",brand="Atlas")
        before=self.s.request("token")
        with self.assertRaises(ValueError):
            self.s.request("call",dict(**before,name="watch_alerts"))
        self.assertEqual(self.s.request("token"),before)
        for n in [1,0,0]:
            self.s=Store(self.s.file)
            self.assertEqual(len(self.run_op("watch_alerts")),n)
        self.s.request("demo",dict(**self.s.request("token"),confirm=True))
        self.assertNotIn("journal",self.s.request("backup"))
