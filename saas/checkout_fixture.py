"""Exercise Django and the Stripe SDK. Only the HTTP transport returns fixtures."""
import hmac
import json
import os
import secrets
import time
from unittest.mock import patch
from urllib.parse import parse_qs

from .billing import Stripe


def subscription_journey(case, path, guest, lang):
    client = case.client
    created = int(time.time())
    secret = Stripe.hook_prefix + secrets.token_hex(20)
    env = dict(FLOW_BILLING_MODE="sandbox", FLOW_BILLING_ORIGIN="https://testserver",
               FLOW_STRIPE_KEY=Stripe.key_prefix + secrets.token_hex(16),
               FLOW_STRIPE_WEBHOOK_SECRET=secret, FLOW_STRIPE_PRICE_PRO_MONTHLY="price_pm",
               FLOW_STRIPE_PRICE_SCALE_ANNUAL="price_sa")
    checkout = dict(id="cs_test_flow", object="checkout.session", livemode=False,
                    url="https://checkout.stripe.com/test", mode="subscription")
    item = dict(id="si_item", quantity=1, price={"id": "price_pm"}, current_period_end=created+86400)
    sub = dict(id="sub_flow", object="subscription", livemode=False, customer="cus_flow",
               status="active", cancel_at_period_end=False, items={"data": [item]})
    portal = dict(id="bps_flow", object="billing_portal.session", livemode=False,
                  url="https://billing.stripe.com/p/session/test")
    commands = []

    def transport(method, url, headers, post_data=None):
        endpoint = url.removeprefix("https://api.stripe.com/v1/")
        data = {"checkout/sessions": checkout, "subscriptions/sub_flow": sub,
                "billing_portal/sessions": portal}[endpoint]
        if method.lower() == "post":
            commands.append(parse_qs(post_data))
        return json.dumps(data).encode(), 200, {}

    def deliver(seq, event, **fields):
        record = dict(object="event", id=f"evt_{seq}", created=created, type=event, livemode=False,
                      data={"object": dict(fields, customer="cus_flow", livemode=False)})
        raw = json.dumps(record).encode()
        digest = hmac.digest(secret.encode(), str(created).encode()+b"."+raw, "sha256").hex()
        response = client.post("/billing/hooks/stripe/", raw, content_type="application/json",
                               HTTP_STRIPE_SIGNATURE=f"t={created},v1={digest}")
        case.assertEqual(response.status_code, 204)

    def status(state, seats=None):
        page = client.get(path)
        case.assertEqual(page.status_code, 200)
        case.assertContains(page, 'dir="rtl"' if lang == "ar" else 'dir="ltr"')
        case.assertEqual(page.context["w"].state, state)
        if seats:
            case.assertEqual(page.context["caps"]["seats"], seats)

    with patch.dict(os.environ, env), patch("stripe.RequestsClient.request", side_effect=transport):
        offer = dict(provider="stripe", plan="pro", interval="monthly")
        case.assertEqual(guest.post(path+"checkout/", offer).status_code, 403)
        case.assertEqual(client.post(path+"checkout/", offer).url, checkout["url"])
        case.assertEqual(commands[-1]["line_items[0][price]"], ["price_pm"])
        status("trial", 2)
        deliver(1, "checkout.session.completed", id=checkout["id"], mode="subscription", subscription=sub["id"])
        status("active", 3)
        deliver(2, "invoice.paid", id="in_flow", currency="usd", amount_paid=8900,
                parent={"subscription_details": {"subscription": sub["id"]}})
        case.assertEqual(client.post(path+"portal/", {"action": "manage"}).url, portal["url"])
        for idx, plan, interval, price, seats in ((3, "scale", "annual", "price_sa", 10),
                                                  (4, "pro", "monthly", "price_pm", 3)):
            request = dict(action="change", plan=plan, interval=interval)
            case.assertEqual(client.post(path+"portal/", request).status_code, 302)
            case.assertEqual(commands[-1]["items[0][price]"], [price])
            case.assertEqual(commands[-1]["proration_behavior"], ["always_invoice"])
            item["price"]["id"] = price
            deliver(idx, "customer.subscription.updated", id=sub["id"])
            status("active", seats)
        case.assertEqual(client.post(path+"portal/", {"action": "cancel"}).status_code, 302)
        case.assertEqual(commands[-1]["cancel_at_period_end"], ["true"])
        sub["cancel_at_period_end"] = True
        deliver(5, "customer.subscription.updated", id=sub["id"])
        status("canceling", 3)
        sub["status"] = "canceled"
        deliver(6, "customer.subscription.deleted", id=sub["id"])
        status("canceled")
        export = client.post(path, {"task": "portable"}).json()
        case.assertEqual(export["state"], "canceled")
        case.assertEqual(len(export["events"]), 2)
        case.assertEqual(export["invoices"][0]["amount_minor"], 8900)
