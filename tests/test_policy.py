import io
import json
import unittest

from local_policy import Sandbox, run


class Entitlements(unittest.TestCase):
    def setUp(self):
        self.box = Sandbox()

    def write(self, op, **data):
        return self.box.apply(dict(actor="operator", approve=True, op=op, **data))

    def state(self):
        return self.box.apply(dict(actor="operator", op="status"))

    def access(self, actor, surface, capability="research"):
        return self.box.apply(dict(op="access", actor=actor, surface=surface,
                                   capability=capability))["allowed"]

    def test_P009_verification_and_assignment(self):
        for side in ("desktop","mcp"):
            self.assertFalse(self.access("operator",side))
        self.write("start",plan="studio",trial=False)
        for side in ("desktop","mcp"):
            for feature in ("research","images","team"):
                self.assertFalse(self.access("guest",side,feature))
                self.assertEqual(self.access("analyst",side,feature),feature=="research")
                self.assertTrue(self.access("operator",side,feature))

    def test_P061_trial_cutoff_and_cancel(self):
        trial = self.write("start",plan="solo",trial=True)
        self.assertEqual(trial["cutoff"], "2027-01-08T00:00:00Z")
        self.write("advance",to="2027-01-07T23:59:59Z")
        self.write("cancel")
        self.assertTrue(self.access("analyst","desktop"))
        end = self.write("advance",to="2027-05-10T00:00:00Z")
        self.assertEqual((end["phase"],end["invoice_count"]),("expired",0))
        self.assertFalse(self.access("operator","mcp"))

    def test_P062_dated_fixture_terms(self):
        data = self.box.apply(dict(op="catalog",language="ar"))
        self.assertEqual((data["effective"],data["currency"],data["minor_per_unit"]),
                         ("2026-12-30","USD",100))
        self.assertIn("تجريبية",data["notice"])
        expected = [
            ("solo",3001,30,[(10,None),(1,None),(1,None),(100,7),(12,30)]),
            ("studio",8101,90,[(50,None),(5,None),(3,None),(800,30),(60,90)])]
        self.assertEqual(len(data["plans"]),2)
        for record,(plan,amount,days,limits) in zip(data["plans"],expected):
            self.assertEqual((record["plan"],record["price_minor"],record["period_days"]),
                             (plan,amount,days))
            self.assertEqual([q["unit"] for q in record["quotas"]],
                             ["watches","seats","workspaces","lookups","image_credits"])
            self.assertEqual([(q["quantity"],q["reset_days"]) for q in record["quotas"]],limits)

    def test_P063_cancel_quote_confirm_once(self):
        self.write("start",plan="solo",trial=False)
        old = self.write("advance",to="2027-01-16T00:00:00Z")
        q = self.write("preview",plan="studio")
        self.assertEqual((q["effective"],q["period_end"]),("2027-01-16T00:00:00Z","2027-04-16T00:00:00Z"))
        self.assertEqual((q["credit_minor"],q["due_minor"]),(1501,6600))
        self.write("discard",quote_id=q["quote_id"])
        self.assertEqual(self.state(),old)
        with self.assertRaises(ValueError):
            self.write("confirm",quote_id=q["quote_id"])
        q = self.write("preview",plan="studio")
        q["due_minor"] = 0
        applied = self.write("confirm",quote_id=q["quote_id"])
        self.assertEqual(applied["due_minor"],6600)
        state = self.state()
        self.assertEqual((state["invoice_count"],state["last_invoice"]["due_minor"]),(2,6600))
        self.assertTrue(self.write("confirm",quote_id=q["quote_id"])["replayed"])
        self.assertEqual(self.state(),state)

    def test_P063_quote_invalidated_by_clock_and_jobs(self):
        self.write("start",plan="solo",trial=False)
        first = self.write("preview",plan="studio")
        self.write("advance",to="2027-01-01T00:00:01Z")
        with self.assertRaises(ValueError):
            self.write("confirm",quote_id=first["quote_id"])
        second = self.write("preview",plan="studio")
        self.write("reserve",job_id="job-1",units=9)
        with self.assertRaises(ValueError):
            self.write("confirm",quote_id=second["quote_id"])
        with self.assertRaises(ValueError):
            self.write("preview",plan="studio")
        self.write("complete",job_id="job-1")
        self.assertEqual(self.write("preview",plan="studio")["credit_minor"],750)

    def test_P063_carry_applied_once(self):
        self.write("start",plan="studio",trial=False)
        q = self.write("preview",plan="solo")
        self.assertEqual((q["due_minor"],q["carry_after_minor"]),(0,5100))
        self.write("confirm",quote_id=q["quote_id"])
        paid = self.write("advance",to="2027-01-31T00:00:00Z")
        self.assertEqual((paid["phase"],paid["carry_minor"]),("active",2099))
        due = self.write("advance",to="2027-03-02T00:00:00Z")
        self.assertEqual((due["phase"],due["last_invoice"]["due_minor"]),("due",902))
        self.write("settle",invoice_id=due["last_invoice"]["invoice_id"])
        self.assertEqual(self.state()["carry_minor"],0)

    def test_P064_settlement_deduplication(self):
        self.write("start",plan="solo",trial=True)
        due = self.write("advance",to="2027-01-08T00:00:00Z")
        key = due["last_invoice"]["invoice_id"]
        self.write("fail",invoice_id=key)
        self.assertTrue(self.write("fail",invoice_id=key)["replayed"])
        for side in ("desktop","mcp"):
            self.assertFalse(self.access("analyst",side))
        self.write("settle",invoice_id=key)
        settled = self.state()
        for side in ("desktop","mcp"):
            self.assertTrue(self.access("analyst",side))
            self.assertTrue(self.write("settle",invoice_id=key,surface=side)["replayed"])
        self.assertEqual(self.state(),settled)
        self.assertEqual(settled["restored"],1)
        with self.assertRaises(ValueError):
            self.write("fail",invoice_id=key)

    def test_P064_unpaid_expiry(self):
        self.write("start",plan="solo",trial=False)
        expired = self.write("advance",to="2027-04-01T00:00:00Z")
        self.assertEqual((expired["phase"],expired["invoice_count"]),("expired",2))
        with self.assertRaises(ValueError):
            self.write("settle",invoice_id="invoice-2")
        self.assertFalse(self.access("operator","mcp"))

    def test_P065_paid_remainder(self):
        self.write("start",plan="solo",trial=False)
        self.write("advance",to="2027-01-16T00:00:00Z")
        canceled = self.write("cancel")
        self.assertFalse(canceled["renew"])
        self.assertEqual(canceled["cutoff"],"2027-01-31T00:00:00Z")
        self.write("advance",to="2027-01-30T23:59:59Z")
        self.assertTrue(self.access("operator","desktop"))
        ended = self.write("advance",to=canceled["cutoff"])
        self.assertEqual((ended["phase"],ended["invoice_count"]),("expired",1))
        self.assertFalse(self.access("operator","mcp"))

    def test_P073_reservations(self):
        self.write("start",plan="solo",trial=False)
        for units in (True,1.5,-1,13):
            with self.assertRaises(ValueError):
                self.write("reserve",job_id="job-1",units=units)
        self.write("reserve",job_id="job-1",units=8)
        self.assertEqual(self.state()["credits"]["available"],4)
        with self.assertRaises(ValueError):
            self.write("reserve",job_id="job-2",units=5)
        self.write("release",job_id="job-1")
        self.assertEqual(self.state()["credits"]["available"],12)
        with self.assertRaises(ValueError):
            self.write("complete",job_id="job-1")
        self.write("reserve",job_id="job-2",units=5)
        self.write("complete",job_id="job-2")
        self.assertTrue(self.write("complete",job_id="job-2")["replayed"])
        self.assertEqual(self.state()["credits"],dict(allowance=12,reserved=0,charged=5,available=7))
        self.write("reserve",job_id="job-3",units=2)
        self.write("advance",to="2027-01-31T00:00:00Z")
        with self.assertRaises(ValueError):
            self.write("complete",job_id="job-3")
        self.write("settle",invoice_id="invoice-2")
        self.write("complete",job_id="job-2")
        self.assertEqual(self.state()["credits"]["charged"],0)

    def test_validation_and_isolation(self):
        start = dict(op="start",plan="solo",trial=False)
        for item in [start,dict(start,actor="guest",approve=True), dict(start,actor="operator",approve=1),
                     dict(start,actor="operator",approve=True,extra="ignored")]:
            with self.assertRaises(ValueError):
                self.box.apply(item)
        self.assertEqual(self.state()["revision"],0)
        self.write("start",plan="solo",trial=False)
        self.assertFalse(self.access("operator","desktop","team"))
        self.assertEqual(Sandbox().apply(dict(op="status"))["phase"],"inactive")
        for stamp in ("2026-01-01T00:00:00Z","2027-15-01T00:00:00Z","2027-01-01"):
            with self.assertRaises(ValueError):
                self.write("advance",to=stamp)

    def test_json_lines_cli(self):
        inp=io.BytesIO(b'{"op":"catalog","language":"ar"}\n{"op":"start","actor":"operator",'
                       b'"approve":true,"plan":"solo","trial":true}\n{"op":"status","op":"cancel"}\n'
                       b'{"op":"access","surface":"mcp","actor":"analyst","capability":"research"}\n')
        out=io.BytesIO()
        self.assertEqual(run(inp,out),1)
        rows=[json.loads(line) for line in out.getvalue().splitlines()]
        self.assertTrue(all(row["simulation"] for row in rows))
        self.assertEqual([row["ok"] for row in rows],[True,True,False,True])
        self.assertTrue(rows[-1]["result"]["allowed"])


if __name__ == "__main__":
    unittest.main()
