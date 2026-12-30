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
    def test_padded_legacy(self):
        item=dict(self.a.request("state")["rows"][0])
        row={k:item[k] for k in "id brand account platform date kind views topic format hook".split()}
        row.update(source="https://example.org/s",account=" @WITHDRAW ",platform=" Reels ")
        submit(self.a,dict(rows=[row,dict(row,id="extra",account="withdraw")]))
        self.remove(scope="instagram",account=" @Withdraw ")
        self.assertFalse(self.a.request("state")["rows"])
        with self.assertRaises(ValueError):submit(self.a,dict(rows=[dict(row,account=" WITHDRAW ")]))
    def test_previous_legacy_version(self):
        self.a.request("demo",dict(**self.a.request("token"),confirm=True))
        prior=self.a.request("backup")
        self.a.request("call",dict(**self.a.request("token"),approve=True,name="memory",arguments=dict(action="save",key="city",value="Riyadh")))
        changed=self.a.request("backup")
        submit(self.a,prior)
        self.remove(scope="workspace")
        for archive in (prior,changed):
            with self.assertRaises(ValueError):submit(self.a,archive)
    def test_family(self):
        archives=[self.backup]
        for i in range(3):
            submit(self.a,archives[0 if i<2 else -1])
            archives.append(self.a.request("backup"))
        self.remove(scope="workspace")
        for archive in archives:
            with self.assertRaises(ValueError):submit(self.a,archive)
        submit(self.a,self.untouched)
    def test_prior_to_account_change(self):
        submit(self.a,self.untouched)
        earlier=self.a.request("backup")
        submit(self.a,dict(schema="flowstack/2",observations=[self.clip]))
        self.remove(scope="instagram",account="withdraw")
        self.remove(scope="workspace")
        with self.assertRaises(ValueError):submit(self.a,earlier)
        self.assertEqual(self.untouched,self.b.request("backup"))
