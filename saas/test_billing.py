"""Sandbox contracts with signed synthetic events and offline HTTP doubles."""
import hmac
import json
import os
import secrets
import time
from types import SimpleNamespace
from unittest.mock import patch

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory, TestCase
from django.utils import timezone

from . import billing
from .commerce import BillingAccount, BillingEvent, Invoice
from .services import start


class BillingTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        email = "fixture" + "@" + "example.invalid"
        self.user = get_user_model().objects.create_user(username="fixture", email=email)
        EmailAddress.objects.create(user=self.user, email=email, primary=True, verified=True)
        self.ws = start(self.user, "Example", "example.invalid")
        self.now = int(time.time())
        self.until = self.now + 86400
        self.env = {
            "FLOW_BILLING_MODE": "sandbox", "FLOW_BILLING_ORIGIN": "https://example.invalid",
            "FLOW_PADDLE_CHECKOUT_URL": "https://example.invalid/pay",
        }
        for gateway in (billing.Stripe, billing.Paddle):
            prefix = "FLOW_" + gateway.name
            self.env[prefix + "_KEY"] = gateway.key_prefix + secrets.token_hex(20)
            self.env[prefix + "_WEBHOOK_SECRET"] = gateway.hook_prefix + secrets.token_hex(24)
            self.env[prefix + "_PRICE_PRO_MONTHLY"] = gateway.price_prefix + "pm"
            self.env[prefix + "_PRICE_SCALE_ANNUAL"] = gateway.price_prefix + "sa"
        self.enterContext(patch.dict(os.environ, self.env))
        self.stripe = self.enterContext(patch.object(billing.Stripe, "api")).return_value
        self.http = self.enterContext(patch("requests.request"))
        self.stripe.checkout.sessions.create.return_value = SimpleNamespace(
            id="cs_test_checkout", livemode=False, url="https://checkout.stripe.com/test")
        self.current = {"id": "sub_a", "customer": "cus_a", "status": "active",
                        "livemode": False, "cancel_at_period_end": False,
                        "items": {"data": [{"quantity": 1, "id": "si_a",
                                            "price": {"id": "price_pm"},
                                            "current_period_end": self.until}]}}
        self.fetch = self.stripe.subscriptions.retrieve
        self.fetch.return_value.to_dict.return_value = self.current

    def post(self, view, **values):
        req = self.factory.post("/", values)
        req.user = self.user
        return view(req, self.ws.pk)

    def buy(self, provider="stripe"):
        return self.post(billing.checkout, provider=provider, plan="pro", interval="monthly")

    def deliver(self, event, provider="stripe", offset=0, altered=False):
        body = json.dumps(event).encode()
        ts = str(int(time.time()) + offset)
        secret = self.env["FLOW_" + provider.upper() + "_WEBHOOK_SECRET"].encode()
        sep = b"." if provider == "stripe" else b":"
        digest = hmac.digest(secret, ts.encode() + sep + body, "sha256").hex()
        headers = ({"HTTP_STRIPE_SIGNATURE": f"t={ts},v1={digest}"} if provider == "stripe"
                   else {"HTTP_PADDLE_SIGNATURE": f"ts={ts};h1={digest}"})
        req = self.factory.post("/", body + (b" " if altered else b""),
                                content_type="application/json", **headers)
        return billing.webhook(req, provider).status_code

    def event(self, num=1, kind="checkout.session.completed", **overrides):
        obj = {"id": "cs_test_checkout", "mode": "subscription",
               "customer": "cus_a", "subscription": "sub_a", "livemode": False}
        obj.update(overrides)
        return {"object": "event", "id": f"evt_{num}", "type": kind,
                "created": self.now, "livemode": False, "data": {"object": obj}}

    def activate(self):
        self.assertEqual(self.buy().status_code, 302)
        self.assertEqual(self.deliver(self.event()), 204)
        self.ws.refresh_from_db()
        self.assertEqual((self.ws.plan, self.ws.state), ("pro", "active"))

    def test_gate_and_authorization(self):
        with patch.dict(os.environ, {"FLOW_BILLING_MODE": "live"}):
            self.assertEqual(self.buy().status_code, 503)
        with patch.dict(os.environ, {"FLOW_STRIPE_KEY": "invalid"}):
            self.assertEqual(self.buy().status_code, 503)
        self.assertEqual(self.post(billing.checkout, plan="enterprise", interval="annual").status_code, 400)
        self.assertEqual(self.post(billing.portal).status_code, 409)
        self.user = get_user_model().objects.create_user(username="other")
        with self.assertRaises(PermissionDenied):
            self.buy()
        self.assertFalse(self.stripe.checkout.sessions.create.called)
        self.assertFalse(BillingAccount.objects.exists())

    def test_checkout_signature_and_replay(self):
        self.assertEqual(self.buy().status_code, 302)
        params = self.stripe.checkout.sessions.create.call_args.args[0]
        self.assertTrue(params["allow_promotion_codes"])
        self.assertEqual(params["line_items"], [{"price": "price_pm", "quantity": 1}])
        self.assertEqual(self.post(billing.checkout, plan="scale", interval="annual").status_code, 409)
        self.assertEqual(self.deliver(self.event(), altered=True), 400)
        self.assertEqual(self.deliver(self.event(), offset=500), 400)
        self.assertEqual(self.deliver(dict(self.event(), livemode=True)), 400)
        self.assertEqual(self.deliver(self.event(id="cs_test_unknown")), 409)
        self.assertFalse(self.fetch.called)
        self.assertEqual(self.deliver(self.event()), 204)
        self.assertEqual(self.deliver(self.event()), 204)
        self.assertEqual(self.deliver(self.event(customer="cus_b")), 400)
        self.assertEqual(self.fetch.call_count, 1)
        self.assertEqual(BillingEvent.objects.count(), 1)
        self.assertEqual(self.buy().status_code, 409)

    def test_wrong_price_or_customer_rolls_back(self):
        self.buy()
        self.current["items"]["data"][0]["price"]["id"] = "price_sa"
        self.assertEqual(self.deliver(self.event()), 400)
        self.current["items"]["data"][0]["price"]["id"] = "price_pm"
        self.assertEqual(self.deliver(self.event(customer="cus_else")), 400)
        self.assertFalse(BillingEvent.objects.exists())
        self.assertIsNone(BillingAccount.objects.get().subscription)

    def test_failed_payment_grace_recovery_and_old_invoice(self):
        self.activate()
        base = dict(id="in_a", parent={"subscription_details": {"subscription": "sub_a"}},
                    amount_due=8900, amount_paid=8900, currency="usd")
        self.current["status"] = "past_due"
        self.assertEqual(self.deliver(self.event(2, "invoice.payment_failed", **base)), 204)
        self.ws.refresh_from_db()
        grace = self.ws.grace
        self.assertGreater(grace, timezone.now())
        self.assertEqual(self.deliver(self.event(3, "invoice.payment_failed", **base)), 204)
        self.ws.refresh_from_db()
        self.assertEqual(grace, self.ws.grace)
        self.current["status"] = "active"
        self.assertEqual(self.deliver(self.event(4, "invoice.paid", **base)), 204)
        late = dict(self.event(5, "invoice.payment_failed", **base), created=self.now - 30)
        self.assertEqual(self.deliver(late), 204)
        self.ws.refresh_from_db()
        self.assertEqual(self.ws.state, "active")
        self.assertIsNone(self.ws.grace)
        row = Invoice.objects.get()
        self.assertEqual((row.status, row.amount_minor), ("paid", 8900))

    def test_change_cancel_and_resume(self):
        self.activate()
        self.assertEqual(self.post(billing.portal, action="change", plan="scale",
                                   interval="annual").status_code, 302)
        params = self.stripe.subscriptions.update.call_args.args[1]
        self.assertEqual(params["proration_behavior"], "always_invoice")
        self.assertEqual(params["items"][0]["price"], "price_sa")
        self.assertEqual(self.post(billing.portal, action="cancel").status_code, 302)
        self.current["cancel_at_period_end"] = True
        event = self.event(2, "customer.subscription.updated", id="sub_a")
        self.assertEqual(self.deliver(event), 204)
        self.ws.refresh_from_db()
        self.assertEqual(self.ws.state, "canceling")
        self.assertEqual(self.post(billing.portal, action="resume").status_code, 302)
        self.stripe.subscriptions.update.assert_called_with("sub_a", {"cancel_at_period_end": False})
        self.stripe.billing_portal.sessions.create.return_value = SimpleNamespace(
            livemode=False, url="https://billing.stripe.com/p/session/fixture")
        self.assertEqual(self.post(billing.portal).status_code, 302)

    def test_suspension_survives_subscription_updates(self):
        self.activate()
        self.ws.state = "suspended"
        self.ws.save()
        self.assertEqual(self.deliver(self.event(2, "customer.subscription.updated", id="sub_a")), 204)
        self.ws.refresh_from_db()
        self.assertEqual(self.ws.state, "suspended")

    def test_owner_bound_sandbox_page(self):
        from .test_core import identity
        page = billing.PADDLE_PAGE
        address = page + "?_ptxn=txn_private"
        token = "test_" + secrets.token_hex(16)
        with patch.dict(os.environ, {
                "FLOW_BILLING_ORIGIN": "https://testserver",
                "FLOW_PADDLE_CHECKOUT_URL": "https://testserver" + page,
                "FLOW_PADDLE_CLIENT_TOKEN": "live_disabled"}):
            self.assertEqual(self.buy("paddle").status_code, 503)
            self.assertNotIn("paddle", [o[0] for o in billing.offerings()])
            self.assertFalse(self.http.called)
            os.environ["FLOW_PADDLE_CLIENT_TOKEN"] = token
            self.http.return_value.status_code = 201
            self.http.return_value.json.return_value = {"data": {
                "id": "txn_private", "checkout": {"url": "https://testserver" + address}}}
            self.assertEqual(self.buy("paddle").url, "https://testserver" + address)
            self.client.force_login(identity("elsewhere"))
            self.assertEqual(self.client.get(address, secure=True).status_code, 403)
            self.client.force_login(self.user)
            self.assertEqual(self.client.get(address + "&_ptxn=txn_other", secure=True).status_code, 400)
            self.assertEqual(self.client.get(page + "?_ptxn=txn_other", secure=True).status_code, 403)
            self.assertEqual(self.client.get(address).status_code, 503)
            self.client.get("/?lang=ar", secure=True)
            reply = self.client.get(address, secure=True)
            self.assertContains(reply, "الدفع التجريبي")
            self.assertContains(reply, token)
            self.assertContains(reply, "cdn.paddle.com/paddle/v2/paddle.js")
            self.assertNotContains(reply, self.env["FLOW_PADDLE_KEY"])
            self.assertNotContains(reply, self.env["FLOW_PADDLE_WEBHOOK_SECRET"])
            self.assertEqual(reply.headers["Referrer-Policy"], "no-referrer")
            self.assertEqual(self.http.call_count, 1)
            self.ws.refresh_from_db()
            self.assertEqual(self.ws.state, "trial")
            BillingAccount.objects.update(checkout_id=None, pending_price="")
            self.assertEqual(self.client.get(address, secure=True).status_code, 403)

    def test_paddle_signed_checkout(self):
        self.http.return_value.status_code = 201
        self.http.return_value.json.return_value = {"data": {
            "id": "txn_one", "checkout": {"url": "https://example.invalid/pay?_ptxn=txn_one"}}}
        self.assertEqual(self.buy("paddle").status_code, 302)
        self.assertEqual(self.http.call_args.args[1], "https://sandbox-api.paddle.com/transactions")
        self.assertFalse(self.http.call_args.kwargs["allow_redirects"])
        self.http.return_value.status_code = 200
        self.http.return_value.json.return_value = {"data": {
            "id": "sub_p", "customer_id": "ctm_p", "status": "active",
            "items": [{"price": {"id": "pri_pm"}, "quantity": 1}],
            "current_billing_period": {"ends_at": billing.timestamp(self.until).isoformat()}}}
        event = {"event_id": "evt_p", "event_type": "transaction.completed",
                 "occurred_at": timezone.now().isoformat(),
                 "data": {"id": "txn_one", "subscription_id": "sub_p", "customer_id": "ctm_p",
                          "currency_code": "USD", "details": {"totals": {"grand_total": "8900"}}}}
        self.assertEqual(self.deliver(event, "paddle", offset=-30), 400)
        self.assertEqual(self.deliver(event, "paddle", altered=True), 400)
        self.assertEqual(self.deliver(event, "paddle"), 204)
        self.assertEqual(self.deliver(event, "paddle"), 204)
        self.assertEqual(Invoice.objects.get().currency, "usd")
        self.assertEqual(self.http.call_count, 2)
        self.ws.refresh_from_db()
        self.assertEqual((self.ws.plan, self.ws.state), ("pro", "active"))

    def test_catalog_is_offline_and_filters_invalid_configuration(self):
        with patch.dict(os.environ, self.env, clear=True):
            self.assertEqual(billing.offerings(), [
                ("stripe", "pro", "monthly"), ("stripe", "scale", "annual"),
                ("paddle", "pro", "monthly"), ("paddle", "scale", "annual")])
            os.environ["FLOW_STRIPE_PRICE_STARTER_MONTHLY"] = "price_pm"
            self.assertEqual({x[0] for x in billing.offerings()}, {"paddle"})
            os.environ["FLOW_PADDLE_CHECKOUT_URL"] = "http://example.invalid/pay"
            self.assertEqual(billing.offerings(), [])
        self.assertFalse(self.http.called)
        self.assertFalse(self.stripe.checkout.sessions.create.called)

    def refresh(self, checkout_id="cs_test_checkout"):
        return self.post(billing.portal, action="refresh_checkout", checkout_id=checkout_id)

    def test_stripe_retry_and_verified_expiry(self):
        sessions = self.stripe.checkout.sessions
        sessions.create.side_effect = billing.requests.RequestException()
        self.assertEqual(self.buy().status_code, 502)
        first = sessions.create.call_args.kwargs["options"]["idempotency_key"]
        sessions.create.side_effect = None
        self.assertEqual(self.buy().status_code, 302)
        self.assertEqual(first, sessions.create.call_args.kwargs["options"]["idempotency_key"])
        self.assertEqual(self.refresh("cs_test_other").status_code, 409)
        self.assertFalse(sessions.retrieve.called)
        current = SimpleNamespace(id="cs_test_checkout", livemode=False, mode="subscription",
                                  subscription=None, customer=None, status="open")
        sessions.retrieve.return_value = current
        self.assertEqual(self.refresh().status_code, 409)
        current.status, current.livemode = "expired", True
        self.assertEqual(self.refresh().status_code, 400)
        current.livemode, current.customer = False, "cus_other"
        self.assertEqual(self.refresh().status_code, 400)
        current.customer = None
        self.assertEqual(self.buy().status_code, 409)
        self.assertEqual(self.refresh().status_code, 302)
        account = BillingAccount.objects.get()
        self.assertIsNone(account.checkout_id)
        self.assertEqual(account.pending_price, "")
        sessions.create.return_value.id = "cs_test_retry"
        self.assertEqual(self.buy().status_code, 302)
        self.assertNotEqual(first, sessions.create.call_args.kwargs["options"]["idempotency_key"])
        self.assertEqual(self.deliver(self.event()), 409)
        self.assertEqual(BillingAccount.objects.get().checkout_id, "cs_test_retry")
        self.assertEqual(self.refresh().status_code, 409)

    def test_paddle_recovery_needs_canceled_transaction(self):
        account = BillingAccount.objects.create(
            workspace=self.ws, provider="paddle", checkout_id="txn_old", pending_price="pri_pm")
        self.http.return_value.status_code = 200
        row = {"id": "txn_old", "status": "ready", "customer_id": None,
               "subscription_id": None, "collection_mode": "automatic"}
        self.http.return_value.json.return_value = {"data": row}
        self.assertEqual(self.refresh("txn_old").status_code, 409)
        row.update(status="canceled", id="txn_wrong")
        self.assertEqual(self.refresh("txn_old").status_code, 400)
        row.update(id="txn_old", subscription_id="sub_issued")
        self.assertEqual(self.refresh("txn_old").status_code, 409)
        row.update(subscription_id=None)
        self.assertEqual(self.refresh("txn_old").status_code, 302)
        self.assertEqual(self.http.call_args.args,
                         ("GET", "https://sandbox-api.paddle.com/transactions/txn_old"))
        account.refresh_from_db()
        self.assertIsNone(account.checkout_id)
        self.assertEqual(account.pending_price, "")

    def test_downgrade_counts_members_invites_and_monitors(self):
        from datetime import timedelta
        from .models import Invitation, Membership, Monitor

        self.activate()
        owner = Membership.objects.get(workspace=self.ws)
        invitation = Invitation.objects.create(
            workspace=self.ws, email=self.user.email, role="viewer", sender=owner,
            expires=timezone.now() + timedelta(hours=1))
        params = {"action": "change", "plan": "starter", "interval": "monthly"}
        with patch.dict(os.environ, {"FLOW_STRIPE_PRICE_STARTER_MONTHLY": "price_sm"}):
            self.assertEqual(self.post(billing.portal, **params).status_code, 409)
            invitation.expires = timezone.now() - timedelta(seconds=1)
            invitation.save()
            second = Membership.objects.create(
                workspace=self.ws, user=get_user_model().objects.create_user(username="second"),
                role="viewer")
            self.assertEqual(self.post(billing.portal, **params).status_code, 409)
            second.delete()
            for i in range(6):
                Monitor.objects.create(workspace=self.ws, target=str(i), approver=owner, provider="test")
            self.assertEqual(self.post(billing.portal, **params).status_code, 409)
            self.assertFalse(self.stripe.subscriptions.update.called)
            Monitor.objects.filter(workspace=self.ws, target="5").delete()
            self.assertEqual(self.post(billing.portal, **params).status_code, 302)

    def test_expired_trial_can_renew_without_a_downgrade(self):
        from datetime import timedelta
        from .models import Monitor, Membership

        owner = Membership.objects.get(workspace=self.ws)
        self.ws.plan, self.ws.state = "pro", "expired"
        self.ws.until = timezone.now() - timedelta(hours=1)
        self.ws.save()
        for i in range(6):
            Monitor.objects.create(workspace=self.ws, target=str(i), approver=owner, provider="test")
        with patch.dict(os.environ, {"FLOW_STRIPE_PRICE_STARTER_MONTHLY": "price_sm"}):
            self.assertEqual(self.post(billing.checkout, plan="starter", interval="monthly").status_code, 409)
            self.assertEqual(self.buy().status_code, 302)
