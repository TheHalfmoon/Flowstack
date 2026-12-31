"""Use actual row locks for the last seat and last quota unit."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch
from django.db import connections
from django.test import TransactionTestCase, skipUnlessDBFeature
from .models import Invitation, Receipt
from .services import start, invite, execute, limits, Limit
from .test_core import identity


@skipUnlessDBFeature("has_select_for_update")
class ConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.user = identity("owner")
        self.ws = start(self.user, "Example", "example.invalid")

    def race(self, fn):
        barrier = Barrier(2)
        def worker(n):
            try:
                barrier.wait(timeout=10)
                fn(n)
                return "allowed"
            except Limit:
                return "limited"
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(worker, range(2))), ["allowed", "limited"])

    def test_last_seat(self):
        self.race(lambda n: invite(self.user, self.ws.pk, str(n)+"@"+"example.invalid", "analyst"))
        self.assertEqual(Invitation.objects.count(), 1)

    def test_last_research_unit(self):
        with patch("saas.services.limits", return_value={**limits(self.ws), "research": 1}):
            self.race(lambda n: execute(self.user, self.ws.pk, "research", {}, str(n), "api"))
        self.assertEqual(Receipt.objects.filter(settled=True).count(), 1)

    def test_expired_lease_two_workers(self):
        from datetime import timedelta
        from uuid import uuid4
        from django.utils.timezone import now
        from . import tracking, jobs, channels
        from .models import Scan, Signal
        from .test_channels import XML
        with self.settings(FLOW_PUBLIC_DATA=True):
            m = tracking.follow(self.user, self.ws.pk, "news", "creativecommons.org", 24)
            m.lease = uuid4()
            m.due = now()-timedelta(hours=1)
            m.lease_end = now()-timedelta(minutes=1)
            m.save()
            barrier = Barrier(2)
            def scan(_):
                try:
                    barrier.wait(timeout=10)
                    return jobs.scan(m.pk)
                finally:
                    connections.close_all()
            rows = channels.published(m.target, lambda _: XML)
            with patch.object(channels, "collect", return_value=rows) as read:
                with ThreadPoolExecutor(max_workers=2) as pool:
                    self.assertEqual(sorted(pool.map(scan, (0,1))), ["ok","skipped"])
                self.assertEqual(jobs.scan(m.pk), "skipped")
                read.assert_called_once()
            self.assertEqual(Receipt.objects.filter(settled=True, operation="scan").count(), 1)
            self.assertEqual(Scan.objects.filter(monitor=m, created_count=1).count(), 1)
            self.assertEqual(Signal.objects.filter(monitor=m).count(), 1)
            m.refresh_from_db()
            self.assertIsNone(m.lease)
            self.assertGreater(m.due, now())
