"""Local-only acceptance probes. No accounts, scheduler or real deliveries."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from distribution import apply, validate


class Delivery(unittest.TestCase):
    def setUp(self):
        self.state = {}

    def command(self, action, **args):
        before = deepcopy(self.state)
        response = apply(self.state, dict(action=action, **args))
        self.assertEqual(before, self.state)
        self.assertIs(response["result"]["simulated"], True)
        # Every step crosses a persist and restore boundary.
        self.state = json.loads(json.dumps(response["state"]))
        return response["result"]

    def confirm(self, payload):
        request = self.command("preview", payload=payload)
        self.assertEqual(request["payload"], payload)
        return self.command("confirm", payload=payload, id=request["id"], approved=True)

    def policy(self, action, **args):
        return self.command(action, account="lake", approved=True, **args)

    def test_inquiry_preview_and_two_confirmation_retries(self):
        payload = dict(kind="inquiry", targets=["Lake", "Birch", "شمس"])
        review = self.command("preview", payload=payload)
        self.assertEqual(self.state, {})
        for approved in (False, 1, "yes"):
            with self.assertRaises(ValueError):
                self.command("confirm", approved=approved, payload=payload, id=review["id"])
        for targets in (["A", "B"], ["A", "a", "B"]):
            with self.assertRaises(ValueError):
                self.command("preview", payload=dict(payload, targets=targets))
        job = self.confirm(payload)
        for _ in range(2):
            self.assertEqual(self.confirm(payload), job)
        for _ in range(3):
            receipt = self.command("dispatch", id=job["id"])
            self.assertEqual((receipt["attempts"], receipt["status"]), (1, "simulated_success"))
        view = self.command("view")
        self.assertEqual(view["requests"], 1)
        self.assertEqual([e["action"] for e in view["events"]], ["confirm", "dispatch"])

    def test_subscription_requires_explicit_opt_in_and_remains_pending(self):
        for _ in range(2):
            self.assertEqual(self.command("view")["requests"], 0)
        p = dict(kind="subscription", account="lake", stream="weekly")
        job = self.confirm(p)
        self.assertEqual(self.confirm(p), job)
        self.assertEqual(self.command("view")["requests"], 1)
        self.assertEqual(job["status"], "pending_opt_in")
        self.assertEqual(self.command("dispatch", id=job["id"])["attempts"], 0)
        with self.assertRaises(ValueError):
            self.digest("email")

    def digest(self, channel, stream="weekly", report="R1"):
        return self.confirm(dict(kind="digest", account="lake", stream=stream,
                                 channel=channel, week="2026-03-02", report_id=report))

    def test_weekly_retry_is_per_channel_and_week(self):
        self.policy("preference", stream="weekly", enabled=True)
        email, slack = (self.digest(channel) for channel in ("email", "slack"))
        self.command("dispatch", id=email["id"])
        self.assertEqual(self.command("dispatch", id=slack["id"], fail=True)["status"], "failed")
        for job, attempts in ((email, 1), (slack, 2)):
            done = self.command("dispatch", id=job["id"])
            self.assertEqual((done["attempts"], done["status"]), (attempts, "simulated_success"))
        replacement = self.digest("email", report="R2")
        duplicate = self.command("dispatch", id=replacement["id"])
        self.assertEqual((duplicate["status"], duplicate["attempts"]), ("duplicate_week", 0))

    def test_opt_out_blocks_retry_without_suppressing_other_streams(self):
        for stream in ("weekly", "news"):
            self.policy("preference", stream=stream, enabled=True)
        weekly = self.digest("email")
        news = self.digest("email", "news")
        self.command("dispatch", id=weekly["id"], fail=True)
        self.policy("preference", stream="weekly", enabled=False)
        suppressed = self.command("dispatch", id=weekly["id"])
        self.assertEqual((suppressed["status"], suppressed["attempts"]), ("suppressed", 1))
        self.assertEqual(self.command("dispatch", id=news["id"])["status"], "simulated_success")
        self.policy("preference", stream="weekly", enabled=True)
        self.assertEqual(self.command("dispatch", id=weekly["id"]), suppressed)
        self.assertNotEqual(self.digest("email")["id"], weekly["id"])

    def test_cancel_feedback_and_confirm_only_reviewed_fields(self):
        p = dict(kind="feedback", message="مثال محلي")
        review = self.command("preview", payload=p)
        cancelled = self.command("cancel", id=review["id"])
        self.assertEqual(cancelled["attempts"], 0)
        with self.assertRaises(ValueError):
            self.command("confirm", id=review["id"], payload=p, approved=True)
        with self.assertRaises(ValueError):
            self.command("preview", payload=dict(p, notes="Unreviewed"))
        fresh = self.command("preview", payload=p)
        self.assertNotEqual(fresh["id"], review["id"])
        with self.assertRaises(ValueError):
            self.command("confirm", id=fresh["id"], payload=dict(p, message="changed"), approved=True)
        job = self.confirm(p)
        receipt = self.command("dispatch", id=job["id"])
        self.assertEqual(receipt["payload"], p)
        self.assertEqual(self.command("dispatch", id=job["id"]), receipt)
        self.assertNotIn("message", json.dumps(self.command("view")))

    def publication(self):
        return dict(kind="tiktok", account="lake", asset="local1",
                    caption="An original caption", scheduled_at="2026-03-08T12:00:00Z")

    def grant(self):
        self.policy("grant", enabled=True)
        self.policy("disclosure", value="own_brand")

    def test_schedule_needs_account_grant_disclosure_approval_and_time(self):
        p = self.publication()
        with self.assertRaises(ValueError):
            self.confirm(dict(p, account=""))
        with self.assertRaises(ValueError):
            self.confirm(p)
        self.grant()
        review = self.command("preview", payload=p)
        with self.assertRaises(ValueError):
            self.command("confirm", id=review["id"], payload=p, approved=False)
        job = self.confirm(p)
        early = self.command("dispatch", id=job["id"], now="2026-03-08T11:59:59Z")
        self.assertEqual(early["attempts"], 0)
        self.command("cancel", id=job["id"])
        result = self.command("dispatch", id=job["id"], now=p["scheduled_at"])
        self.assertEqual((result["status"], result["attempts"]), ("cancelled", 0))

    def test_revocation_before_dequeue_blocks_the_first_attempt(self):
        self.grant()
        p = self.publication()
        identity = self.confirm(p)["id"]
        self.policy("grant", enabled=False)
        blocked = self.command("dispatch", id=identity, now=p["scheduled_at"])
        self.assertEqual((blocked["status"], blocked["attempts"]), ("authorization_withdrawn", 0))
        self.assertEqual(self.command("status", id=identity), blocked)

    def test_revoke_then_regrant_cannot_revive_old_job(self):
        self.grant()
        p = self.publication()
        job = self.confirm(p)
        self.policy("grant", enabled=False)
        self.policy("grant", enabled=True)
        blocked = self.command("dispatch", id=job["id"], now=p["scheduled_at"])
        self.assertEqual((blocked["status"], blocked["attempts"]), ("authorization_withdrawn", 0))

    def test_new_disclosure_demands_another_confirmation(self):
        self.grant()
        p = self.publication()
        old = self.confirm(p)
        self.policy("disclosure", value="paid_partnership")
        stale = self.command("dispatch", id=old["id"], now=p["scheduled_at"])
        self.assertEqual((stale["status"], stale["attempts"]), ("approval_stale", 0))
        new = self.confirm(p)
        self.assertNotEqual(new["id"], old["id"])
        success = self.command("dispatch", id=new["id"], now=p["scheduled_at"])
        self.assertEqual(success["status"], "simulated_success")
        self.assertEqual(success["policy"]["disclosure"], "paid_partnership")

    def test_persisted_state_is_separate_and_revalidated(self):
        job = self.confirm(dict(kind="feedback", message="Example"))
        job["payload"]["message"] = "changed"
        self.assertEqual(self.command("status", id=job["id"])["payload"]["message"], "Example")
        validate(self.state)
        with self.assertRaises(ValueError):
            apply({}, dict(action="status", id=job["id"]))
        self.state["journal"][0]["approved"] = False
        with self.assertRaises(ValueError):
            validate(self.state)
        with self.assertRaises(ValueError):
            validate({"journal": [{"action": "view"}] * 501})


if __name__ == "__main__":
    unittest.main()
