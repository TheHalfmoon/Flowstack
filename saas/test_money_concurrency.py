"""PostgreSQL races use real connections and workspace locks. SQLite cannot qualify."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from types import SimpleNamespace
import uuid

from django.db import connections
from django.test import RequestFactory, TransactionTestCase, skipUnlessDBFeature
from django.utils.timezone import now

from . import billing, refunds
from .models import BillingAccount, BillingEvent, Invoice, Refund
from .services import start
from .test_core import identity


@skipUnlessDBFeature("has_select_for_update")
class MoneyConcurrency(TransactionTestCase):
    def setUp(self):
        self.user = identity("fixture")
        self.ws = start(self.user, "Example", "example.invalid")
        self.ws.state = "active"
        self.ws.save()
        self.account = BillingAccount.objects.create(
            workspace=self.ws, provider="stripe", customer="cus_a", subscription="sub_a")

    def race(self, action):
        barrier = Barrier(2)

        def run(index):
            try:
                barrier.wait(timeout=15)
                return action(index)
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            return list(pool.map(run, (0, 1)))

    def test_subscription_changes_keep_newest_state(self):
        at = now()
        prices = {"price_pro": ("pro", "monthly"), "price_scale": ("scale", "annual")}

        def apply(index):
            price = ("price_pro", "price_scale")[index]
            item = {"price": {"id": price}, "quantity": 1, "current_period_end": int(at.timestamp())+7200}
            event = billing.Notice(f"evt_{index}", "customer.subscription.updated",
                                   at-timedelta(seconds=1-index), "sub_a", "cus_a")
            api = SimpleNamespace(prices=prices, subscription=lambda key: {
                "status": "active", "customer": "cus_a", "cancel_at_period_end": False,
                "items": {"data": [item]}})
            billing.reconcile("stripe", api, event, str(index)*64)
        self.race(apply)
        self.ws.refresh_from_db()
        self.account.refresh_from_db()
        self.assertEqual((self.ws.plan, self.account.interval), ("scale", "annual"))
        self.assertEqual(self.account.synced_at, at)
        self.assertEqual(BillingEvent.objects.count(), 2)

    def test_two_reservations_cannot_exceed_paid_invoice(self):
        invoice = Invoice.objects.create(workspace=self.ws, provider="stripe", external_id="in_a",
                                         status="paid", amount_minor=2900, currency="usd", occurred_at=now())

        def reserve(index):
            request = RequestFactory().post("/", {"invoice_id": invoice.pk, "amount_minor": 1500,
                                                  "request_id": str(uuid.uuid4())})
            request.user = self.user
            return refunds.request_refund(request, self.ws.pk).status_code
        self.assertEqual(sorted(self.race(reserve)), [302, 409])
        self.assertEqual(Refund.objects.count(), 1)
        self.assertEqual(invoice.available_minor, 1400)
