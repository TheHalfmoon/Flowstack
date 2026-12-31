from datetime import timedelta
from unittest.mock import patch
from django.core import mail
from django.test import TestCase, override_settings
from django.utils.timezone import now

from .test_core import identity
from .models import Membership, Delivery, Receipt
from .jobs import follow, stop, scan, delta, enqueue, deliver, schedule, providers
from .services import start


def packet(day, value):
    return dict(id="wm-"+str(day).zfill(64), url="https://en.wikipedia.org/wiki/Apple_Inc.",
                value=value, published_at=f"2026-12-{day:02}T00:00:00Z")


@override_settings(FLOW_PUBLIC_DATA=True)
class MonitorTests(TestCase):
    def setUp(self):
        self.u = identity("owner")
        self.w = start(self.u, "Example", "example.invalid")
        self.m = follow(self.u, self.w.pk, "en:Apple_Inc.")
        self.person = Membership.objects.get(workspace=self.w)

    @patch("saas.providers.fetch")
    def test_gap_and_retention(self, fetch):
        fetch.return_value = [packet(28, 2), packet(29, 3)]
        self.assertEqual(scan(self.m.pk), "ok")
        self.assertEqual(scan(self.m.pk), "skipped")
        self.assertEqual(delta(self.m)["change"], 1)
        self.m.refresh_from_db()
        self.m.due = now()
        self.m.save()
        old = self.m.last_success
        fetch.side_effect = providers.ProviderError("busy", 600)
        self.assertEqual(scan(self.m.pk), "failed")
        self.m.refresh_from_db()
        self.assertEqual(self.m.last_success, old)
        self.assertIsNone(delta(self.m))
        self.assertEqual(self.m.snapshot_set.count(), 2)
        self.assertEqual(Receipt.objects.count(), 1)

    @patch("saas.providers.fetch")
    def test_revoke_in_flight(self, fetch):
        def withdraw(*args):
            stop(self.u, self.w.pk, self.m.pk)
            follow(self.u, self.w.pk, "en:Apple_Inc.")
            return [packet(29, 4)]
        fetch.side_effect = withdraw
        self.assertEqual(scan(self.m.pk), "withdrawn")
        self.assertFalse(self.w.snapshot_set.exists())
        self.assertFalse(Receipt.objects.exists())

    def test_quiet_and_repeated_digest(self):
        self.person.digest = "daily"
        self.person.language = "ar"
        self.person.save()
        for _ in range(2):
            schedule(self.person, now())
        d = Delivery.objects.get()
        with self.captureOnCommitCallbacks(execute=True):
            deliver(d.pk)
            deliver(d.pk)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("موجز", mail.outbox[0].subject)
        self.assertIn("/unsubscribe/", mail.outbox[0].body)
        import uuid
        self.person.generation = uuid.uuid4()
        self.person.save()
        schedule(self.person, now())
        self.assertEqual(Delivery.objects.count(), 1)
        d = enqueue(self.person, "alert", "new")
        deliver(d.pk)
        d.refresh_from_db()
        self.assertEqual(d.state, "suppressed")
