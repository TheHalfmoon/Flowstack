"""Request, approval, sandbox HTTP, replay and recovery contracts. No live transport."""
import hmac
import json
import os
import secrets
import time
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
import uuid

from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory, TestCase
from django.utils.timezone import now
import requests

from . import billing, refunds
from .models import BillingAccount, BillingEvent, Invoice, Receipt, Refund
from .services import start
from .test_core import identity


class RefundTests(TestCase):
    def setUp(self):
        self.owner, self.staff = identity("fixture"), identity("reviewer")
        self.staff.is_staff = True
        self.staff.save()
        self.staff.user_permissions.add(Permission.objects.get(
            content_type__app_label="saas", codename="operate"))
        self.ws = start(self.owner, "Example", "example.invalid")
        self.ws.state, self.ws.plan = "active", "pro"
        self.ws.save()
        self.account = BillingAccount.objects.create(
            workspace=self.ws, customer="cus_a", subscription="sub_a", provider="stripe")
        self.invoice = Invoice.objects.create(workspace=self.ws, external_id="in_a", status="paid",
                                              amount_minor=8900, currency="usd", occurred_at=now(),
                                              provider="stripe")
        self.key = uuid.uuid4()
        self.factory = RequestFactory()
        self.env = {"FLOW_BILLING_MODE": "sandbox", "FLOW_SANDBOX_REFUNDS": "1"}
        for cls in billing.Stripe, billing.Paddle:
            prefix = "FLOW_" + cls.name
            self.env[prefix + "_KEY"] = cls.key_prefix + secrets.token_hex(20)
            self.env[prefix + "_WEBHOOK_SECRET"] = cls.hook_prefix + secrets.token_hex(24)
            self.env[prefix + "_PRICE_PRO_MONTHLY"] = cls.price_prefix + "pm"
        self.enterContext(patch.dict(os.environ, self.env))
        self.stripe = self.enterContext(patch("stripe.RequestsClient.request", side_effect=self.transport))
        self.http = self.enterContext(patch("requests.request"))
        self.state = "succeeded"
        self.sent = []
        self.charge = 1250
        self.subscription_state = "active"

    def post(self, amount=1250, invoice=None):
        req = self.factory.post("/", {"invoice_id": invoice or self.invoice.pk, "amount_minor": amount,
                                      "request_id": str(self.key)})
        req.user = self.owner
        return refunds.request_refund(req, self.ws.pk).status_code

    def review(self, action="approve", actor=None, remote=""):
        req = self.factory.post("/", {"action": action, "reason": "Reviewed test",
                                      "external_id": remote})
        req.user = actor or self.staff
        return refunds.review(req, self.key).status_code

    def record(self):
        return {"object": "refund", "id": "re_test", "payment_intent": "pi_a", "status": self.state,
                "metadata": {"flow_refund": str(self.key)}, "amount": self.charge, "currency": "usd"}

    def transport(self, method, url, headers, post_data=None):
        path = urlsplit(url).path
        if path == "/v1/invoices/in_a":
            row = dict(id="in_a", object="invoice", customer="cus_a", status="paid",
                       livemode=False, amount_paid=8900, currency="usd",
                       parent={"subscription_details": {"subscription": "sub_a"}})
        elif path == "/v1/invoice_payments":
            row = dict(object="list", has_more=False, url=path, data=[dict(
                id="inpay_a", object="invoice_payment", invoice="in_a", status="paid", livemode=False,
                amount_paid=8900, currency="usd", payment={"type": "payment_intent", "payment_intent": "pi_a"})])
        elif path == "/v1/refunds":
            self.assertEqual(method.lower(), "post")
            self.sent.append(parse_qs(post_data))
            if self.state == "timeout":
                raise requests.Timeout()
            row = self.record()
        elif path == "/v1/refunds/re_test":
            row = self.record()
        elif path == "/v1/subscriptions/sub_a":
            row = dict(id="sub_a", object="subscription", customer="cus_a", livemode=False,
                       status=self.subscription_state, cancel_at_period_end=False,
                       items={"data": [{"quantity": 1, "current_period_end": int(time.time())+7200,
                                        "price": {"id": "price_pm"}}]})
        else:
            self.fail("unexpected Stripe endpoint")
        return json.dumps(row).encode(), 200, {}

    def deliver(self, event_id="evt_a"):
        raw = json.dumps({"object": "event", "id": event_id, "created": int(time.time()),
                          "livemode": False, "type": "refund.updated",
                          "data": {"object": self.record()}}).encode()
        stamp = str(int(time.time()))
        secret = self.env["FLOW_STRIPE_WEBHOOK_SECRET"]
        sig = hmac.digest(secret.encode(), stamp.encode() + b"." + raw, "sha256").hex()
        return self.factory.post("/", raw, content_type="application/json",
                                 HTTP_STRIPE_SIGNATURE=f"t={stamp},v1={sig}")

    def test_partial_refund_reserves_and_posts_once(self):
        self.assertEqual(self.post(), 302)
        self.assertEqual(self.post(), 302)
        self.assertEqual(self.post(8800), 409)
        self.assertEqual(self.invoice.available_minor, 7650)
        self.assertEqual(self.invoice.refunded_minor, 0)
        self.assertEqual(self.review(), 302)
        self.assertEqual(self.review(), 409)
        self.assertEqual(self.sent[0]["payment_intent"], ["pi_a"])
        self.assertEqual(self.sent[0]["amount"], ["1250"])
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.invoice.net_minor, 7650)
        self.key = uuid.uuid4()
        self.assertEqual(self.post(7651), 409)

    def test_reject_or_block_without_financial_side_effects(self):
        self.assertEqual(self.post(0), 400)
        self.assertEqual(self.post(8901), 409)
        self.post()
        with self.assertRaises(PermissionDenied):
            self.review(actor=self.owner)
        with patch.dict(os.environ, {"FLOW_SANDBOX_REFUNDS": "0"}):
            self.assertEqual(self.review(), 503)
        self.assertEqual(self.review("reject"), 302)
        self.assertEqual(self.invoice.available_minor, 8900)
        self.stripe.assert_not_called()
        self.http.assert_not_called()

    def test_no_cross_workspace_access(self):
        other = start(self.staff, "Other", "other.invalid")
        self.invoice.workspace = other
        self.invoice.save()
        self.assertEqual(self.post(), 409)
        self.assertFalse(Refund.objects.exists())

    def test_full_refund_reconciles_cancellation_without_restoring_quota(self):
        Receipt.objects.create(workspace=self.ws, key="quota", operation="check", surface="api",
                               meters=["api"], fingerprint="test", settled=True)
        self.charge = 8900
        self.subscription_state = "canceled"
        self.post(8900)
        self.assertEqual(self.review(), 302)
        self.ws.refresh_from_db()
        self.assertEqual(self.ws.state, "canceled")
        self.assertEqual(self.invoice.net_minor, 0)
        self.assertEqual(Receipt.objects.count(), 1)

    def test_timeout_recovered_by_signed_event_without_second_post(self):
        self.post()
        self.state = "timeout"
        self.assertEqual(self.review(), 502)
        self.assertEqual(Refund.objects.get().status, "uncertain")
        self.assertEqual(self.review(), 409)
        self.state = "succeeded"
        request = self.deliver()
        self.assertEqual(billing.webhook(request, "stripe").status_code, 204)
        self.assertEqual(billing.webhook(request, "stripe").status_code, 204)
        self.assertEqual(BillingEvent.objects.count(), 1)
        self.assertEqual(self.invoice.refunded_minor, self.charge)
        self.assertEqual(len(self.sent), 1)

    def test_pending_and_reversal(self):
        self.post()
        self.state = "pending"
        self.assertEqual(self.review(), 302)
        self.assertEqual(self.invoice.net_minor, 8900)
        self.assertEqual(self.invoice.available_minor, 7650)
        self.state = "succeeded"
        self.assertEqual(self.review("refresh"), 302)
        self.assertEqual(self.invoice.net_minor, 7650)
        self.state = "failed"
        self.assertEqual(self.review("refresh"), 302)
        self.assertEqual(self.invoice.available_minor, 8900)
        self.assertEqual(len(self.sent), 1)

    def test_paddle_line_adjustment(self):
        self.account.provider = self.invoice.provider = "paddle"
        self.account.customer, self.invoice.external_id = "ctm_a", "txn_a"
        self.account.save()
        self.invoice.save()
        self.post()
        txn = dict(id="txn_a", customer_id="ctm_a", status="completed", subscription_id="sub_a",
                   currency_code="USD", details={"totals": {"grand_total": "8900", "tax": "0"},
                                                 "line_items": [{"id": "txnitm_a"}]})
        adjustment = dict(id="adj_a", action="refund", transaction_id="txn_a", customer_id="ctm_a",
                          reason="Requested refund " + str(self.key), status="pending_approval",
                          currency_code="USD", totals={"total": "1250"})
        self.http.return_value.status_code = 200
        self.http.return_value.json.side_effect = [{"data": txn}, {"data": adjustment}]
        self.assertEqual(self.review(), 302)
        self.assertEqual(self.http.call_args.args, ("POST", "https://sandbox-api.paddle.com/adjustments"))
        self.assertEqual(self.http.call_args.kwargs["json"]["items"],
                         [{"item_id": "txnitm_a", "type": "partial", "amount": "1250"}])
        self.assertEqual(self.invoice.available_minor, 7650)
        self.assertEqual(self.invoice.refunded_minor, 0)
        adjustment["status"] = "approved"
        sub = dict(id="sub_a", customer_id="ctm_a", status="active",
                   items=[{"quantity": 1, "price": {"id": "pri_pm"}}],
                   current_billing_period={"ends_at": self.ws.until.isoformat()})
        self.http.return_value.json.side_effect = [{"data": txn}, {"data": [adjustment]}, {"data": sub}]
        self.assertEqual(self.review("refresh"), 302)
        self.assertEqual(self.invoice.net_minor, 7650)
