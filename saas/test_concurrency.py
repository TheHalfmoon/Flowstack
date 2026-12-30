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
