import tempfile,unittest
from pathlib import Path
from engine import Store
from test_ledger import submit
from scenario_fixture import dataset

class Withdrawal(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.a=Store(Path(t.name)/"profile.db")
        self.b=Store(Path(t.name)/"independent.db")
        base=dataset()["observations"][0]
        self.clip=dict(base,platform="Instagram",account="Withdraw")
        self.other=dict(base,platform="TikTok",account="Other")
        for s,r in ((self.a,[self.clip,self.other]),(self.b,[self.other])):
            submit(s,dict(schema="flowstack/2",observations=r))
        self.untouched=self.b.request("backup")
        self.backup=self.a.request("backup")
    def remove(self,**kw):
        args=dict(**self.a.request("token"),**kw)
        before=self.a.request("backup")
        plan=self.a.request("removal",args)
        with self.assertRaises(ValueError):
            self.a.request("removal",dict(**args,confirm=True,receipt="wrong"))
        self.assertEqual(before,self.a.request("backup"))
        result=self.a.request("removal",dict(**args,confirm=True,receipt=plan["receipt"]))
        self.assertTrue(result["removed"])
        self.assertFalse(result["remote_media_changed"])
        self.assertEqual(self.untouched,self.b.request("backup"))
    def test_account(self):
        self.remove(scope="instagram",account="@withdraw")
        self.a=Store(self.a.file)
        self.assertEqual([x["account"] for x in self.a.request("state")["rows"]],["Other"])
        with self.assertRaises(ValueError):submit(self.a,self.backup)
        with self.assertRaises(ValueError):
            submit(self.a,dict(schema="flowstack/2",observations=[dict(self.clip,account="@WITHDRAW")]))
        self.assertEqual([x["account"] for x in self.a.request("state")["rows"]],["Other"])
    def test_workspace(self):
        self.remove(scope="workspace")
        self.a=Store(self.a.file)
        with self.assertRaises(ValueError):submit(self.a,self.backup)
        self.assertFalse(self.a.request("state")["rows"])
        self.assertEqual(self.b.request("backup"),self.untouched)
        submit(self.a,self.untouched)
        self.assertEqual(len(self.a.request("state")["rows"]),1)
    def test_exact_legacy(self):
        store=self.a
        store.request("demo",dict(**store.request("token"),confirm=True))
        old=store.request("backup")
        self.remove(scope="workspace")
        with self.assertRaises(ValueError):submit(store,old)
        self.assertFalse(store.request("state")["rows"])
