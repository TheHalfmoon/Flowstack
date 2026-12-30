"""Regression checks for saved profiles and explicit permission changes."""
import tempfile,unittest
from pathlib import Path
from engine import Store
from app import Protocol

class ProfileControls(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.s=Store(Path(tmp.name)/"saved.sqlite",examples=True)

    def call(self,name,**args):
        return self.s.request("call",dict(**self.s.request("token"),name=name,arguments=args,approve=True))

    def test_confirm(self):
        self.call("memory",action="save",key="local.brandDraft",value='{"brand":"مقهى"}')
        self.assertEqual(self.call("profiles")["items"],[])
        with self.assertRaises(ValueError):
            self.call("save_brand",brand="مقهى",product="قهوة",audience="طلاب",handle="invalid name")
        self.assertIn("local.brandDraft",self.s.request("state")["settings"]["memory"])
        for audience in ("طلاب","مسافرون"):
            self.call("save_brand",brand="مقهى",product="قهوة",audience=audience,website="https://example.org",handle="@cup")
        view=Store(self.s.file).request("state")
        self.assertNotIn("local.brandDraft",view["settings"]["memory"])
        self.assertEqual(len(view["settings"]["records"]),1)
        self.assertEqual(self.call("profiles")["items"][0]["audience"],"مسافرون")

    def test_renamed_draft(self):
        self.call("memory",action="save",key="local.brandDraft",value='{"brand":"Coffee"}')
        self.call("save_brand",brand="Two",product="Tea",audience="Students")
        self.assertIn("local.brandDraft",self.s.request("state")["settings"]["memory"])
        self.call("save_brand",brand="One",draft_brand="Coffee",product="Coffee",audience="Students")
        self.assertNotIn("local.brandDraft",self.s.request("state")["settings"]["memory"])
        self.assertTrue(all("draft_brand" not in row for row in self.call("profiles")["items"]))

    def test_forget(self):
        start=self.call("briefing")
        self.call("memory",action="save",key="audience",value="Travel")
        self.assertNotEqual(self.call("briefing"),start)
        args=dict(action="delete",key="audience")
        before=self.s.request("token")
        with self.assertRaises(ValueError):
            self.s.request("call",dict(**before,name="manage_memory",arguments=args))
        bot=Protocol(self.s)
        bot.dispatch(dict(jsonrpc="2.0",method="initialize",id=1))
        bot.dispatch(dict(jsonrpc="2.0",method="notifications/initialized"))
        reply=bot.dispatch(dict(jsonrpc="2.0",method="tools/call",id=2,params=dict(name="manage_memory",arguments=args)))
        self.assertTrue(reply["result"]["isError"])
        self.assertEqual(self.s.request("token"),before)
        with self.assertRaises(ValueError):self.call("memory",action="delete")
        self.call("manage_memory",**args)
        self.assertEqual(self.call("briefing"),start)
        self.assertNotIn("audience",Store(self.s.file).request("state")["settings"]["memory"])
