"""Sandbox-only hosted billing. No access changes based on browser redirects."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone as utc
import hashlib
import hmac
import json
import os
import re
import time
from urllib.parse import urlsplit

import requests
import stripe
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, RequestDataTooBig
from django.db import IntegrityError, transaction
from django.db.models import Max
from django.http import HttpResponse, HttpResponseRedirect
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .commerce import BillingAccount, BillingEvent, Invoice
from .models import Audit, Invitation, Membership, Monitor, Workspace
from .services import limits, member


class Disabled(Exception):
    """Sandbox configuration is missing or unsafe."""


class Conflict(Exception):
    """Unmatched event, conflicting operation or ambiguous subscription."""


class Invalid(Exception):
    """Rejected payload or untrusted provider response."""


def require(condition):
    if not condition:
        raise Invalid


def identifier(value, prefix=""):
    require(isinstance(value, str) and value.startswith(prefix)
            and re.fullmatch(r"[A-Za-z0-9_-]{1,200}", value))
    return value


def timestamp(value):
    if type(value) is int:
        return datetime.fromtimestamp(value, utc.utc)
    require(isinstance(value, str))
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(timezone.is_aware(parsed))
    return parsed


def trusted_url(url, hosts):
    parts = urlsplit(url)
    require(parts.scheme == "https" and parts.netloc in hosts and "\\" not in url
            and not any(ord(c) < 32 for c in url))
    return url


def configured_url(name):
    url = os.getenv("FLOW_" + name, "").rstrip("/")
    parts = urlsplit(url)
    if (not parts.hostname or parts.scheme != "https" or parts.username is not None
            or parts.port == 0 or any(ord(ch) <= 32 for ch in url)
            or parts.query or parts.fragment or "\\" in url
            or (name == "BILLING_ORIGIN" and parts.path)):
        raise Disabled
    return url


@dataclass(frozen=True)
class Notice:
    event_id: str
    kind: str
    occurred: datetime
    subscription: str
    customer: str
    checkout_id: str = ""
    # Bill document ID, status, amount in minor units, currency.
    invoice: tuple = ()


@dataclass(frozen=True)
class RefundNotice:
    event_id: str
    kind: str
    occurred: datetime
    remote: str
    correlation: str


class Gateway:
    def __init__(self):
        self.key = os.getenv(f"FLOW_{self.name}_KEY", "")
        self.secret = os.getenv(f"FLOW_{self.name}_WEBHOOK_SECRET", "")
        if (os.getenv("FLOW_BILLING_MODE") != "sandbox"
                or not self.key.startswith(self.key_prefix)
                or not self.secret.startswith(self.hook_prefix)
                or not re.fullmatch(r"[A-Za-z0-9_-]+", self.key)
                or not re.fullmatch(r"[A-Za-z0-9_-]+", self.secret)
                or len(self.key) <= len(self.key_prefix)
                or len(self.secret) <= len(self.hook_prefix)):
            raise Disabled
        self.prices = {}
        for plan in ("starter", "pro", "scale"):
            for interval in ("monthly", "annual"):
                price = os.getenv(f"FLOW_{self.name}_PRICE_{plan}_{interval}".upper())
                if price:
                    if price in self.prices or price == self.price_prefix:
                        raise Disabled
                    self.prices[identifier(price, self.price_prefix)] = (plan, interval)

    def price(self, post):
        choice = (post.get("plan"), post.get("interval"))
        for key, pair in self.prices.items():
            if pair == choice:
                return key
        raise Invalid


class Stripe(Gateway):
    name = "STRIPE"
    key_prefix = "sk_test_"
    hook_prefix = "whsec_"
    price_prefix = "price_"

    def api(self):
        client = stripe.RequestsClient(timeout=4)
        return stripe.StripeClient(self.key, http_client=client, max_network_retries=0).v1

    def current(self, account):
        key = identifier(account.checkout_id, "cs_test_")
        session = self.api().checkout.sessions.retrieve(key)
        require(session.livemode is False and session.id == key and session.mode == "subscription"
                and session.customer == account.customer)
        return session

    def terminal(self, account):
        current = self.current(account)
        return current.status == "expired" and current.subscription is None

    def checkout(self, account, price, back):
        if account.checkout_id:
            current = self.current(account)
            if current.status != "open":
                raise Conflict
            return current.id, trusted_url(current.url, {"checkout.stripe.com"})
        params = dict(mode="subscription", line_items=[{"price": price, "quantity": 1}],
                      success_url=back, cancel_url=back, allow_promotion_codes=True)
        if account.customer:
            params["customer"] = account.customer
        # Stable even if the surrounding transaction and provisional account roll back.
        generation = Audit.objects.filter(workspace_id=account.workspace_id,
                                          action__startswith="checkout:retired:").aggregate(
                                              latest=Max("pk"))["latest"]
        material = [str(account.workspace_id), account.subscription, generation, params]
        key = hashlib.sha256(json.dumps(material, sort_keys=True).encode()).hexdigest()
        session = self.api().checkout.sessions.create(params, options={"idempotency_key": key})
        require(session.livemode is False)
        return identifier(session.id, "cs_test_"), trusted_url(session.url, {"checkout.stripe.com"})

    def portal(self, account, back):
        session = self.api().billing_portal.sessions.create(
            {"customer": account.customer, "return_url": back})
        require(session.livemode is False)
        return trusted_url(session.url, {"billing.stripe.com"})

    def subscription(self, sub):
        obj = self.api().subscriptions.retrieve(identifier(sub, "sub_")).to_dict()
        require(obj["id"] == sub and obj["livemode"] is False)
        return obj

    def change(self, account, action, price):
        obj = self.subscription(account.subscription)
        require(obj["customer"] == account.customer)
        if action == "change":
            item, = obj["items"]["data"]
            require(item["quantity"] == 1 and item["price"]["id"] in self.prices)
            require(obj["status"] == "active" and not obj["cancel_at_period_end"])
            if item["price"]["id"] == price:
                return
            params = {"items": [{"id": item["id"], "price": price, "quantity": 1}],
                      "proration_behavior": "always_invoice", "payment_behavior": "error_if_incomplete"}
        else:
            params = {"cancel_at_period_end": action == "cancel"}
        self.api().subscriptions.update(account.subscription, params)

    def verify(self, raw, headers):
        header = headers.get("Stripe-Signature", "")
        require(len(header) < 4096)
        try:
            stripe.Webhook.construct_event(raw, header, self.secret, tolerance=300)
        except stripe.SignatureVerificationError as exc:
            raise Invalid from exc
        stamps = [int(p[2:]) for p in header.split(",") if p.startswith("t=")]
        require(len(stamps) == 1 and abs(time.time() - stamps[0]) <= 300)
        event = json.loads(raw)
        require(event["livemode"] is False and event["object"] == "event"
                and not event.get("account") and not event.get("context"))
        kind, data = event["type"], event["data"]["object"]
        checkout_id, invoice = "", ()
        if kind in ("refund.created", "refund.updated", "refund.failed"):
            require(data["object"] == "refund")
            return RefundNotice(identifier(event["id"], "evt_"), kind, timestamp(event["created"]),
                                identifier(data["id"], "re_"), data["metadata"].get("flow_refund", ""))
        if kind == "checkout.session.completed":
            require(data["mode"] == "subscription")
            checkout_id = identifier(data["id"], "cs_test_")
            sub = data["subscription"]
        elif kind in {"invoice.paid", "invoice.payment_failed"}:
            sub = data["parent"]["subscription_details"]["subscription"]
            paid = kind == "invoice.paid"
            invoice = (identifier(data["id"], "in_"), "paid" if paid else "failed",
                       data["amount_paid" if paid else "amount_due"], data["currency"])
        elif kind in {"customer.subscription." + op for op in
                      ("created", "updated", "deleted", "paused", "resumed")}:
            sub = data["id"]
        else:
            return None
        require(data["livemode"] is False)
        return Notice(identifier(event["id"], "evt_"), kind, timestamp(event["created"]),
                      identifier(sub, "sub_"), identifier(data["customer"], "cus_"),
                      checkout_id, invoice)


PADDLE_PAGE = "/billing/paddle/pay"


def paddle_target():
    """Permit a private provider-approved host or the built-in sandbox page."""
    target = configured_url("PADDLE_CHECKOUT_URL")
    token = ""
    if urlsplit(target).path == PADDLE_PAGE:
        from django.conf import settings
        token = os.getenv("FLOW_PADDLE_CLIENT_TOKEN", "")
        if (target != settings.PUBLIC_ORIGIN + PADDLE_PAGE
                or settings.PUBLIC_ORIGIN != configured_url("BILLING_ORIGIN")
                or not re.fullmatch(r"test_[a-zA-Z0-9_-]{12,100}", token)):
            raise Disabled
    return target, token


@login_required
@require_GET
def paddle_page(request):
    """Only the initiating workspace owner can load a pending checkout."""
    from django.shortcuts import render

    def display():
        api = Paddle()
        target, token = paddle_target()
        if not token or target != request.build_absolute_uri(request.path):
            raise Disabled
        values = request.GET.getlist("_ptxn")
        require(len(values) == 1 and len(request.GET) == 1)
        checkout_id = identifier(values[0], "txn_")
        account = BillingAccount.objects.filter(
            provider="paddle", checkout_id=checkout_id,
            workspace__owner=request.user).first()
        if not account:
            raise PermissionDenied
        ws = member(request.user, account.workspace_id, "billing")
        if (ws.state not in ("trial", "expired", "canceled") or ws.plan == "enterprise"
                or account.pending_price not in api.prices):
            raise Conflict
        plan, interval = api.prices[account.pending_price]
        return render(request, "saas/paddle.html", {
            "token": token, "plan": plan, "interval": interval,
            "back": configured_url("BILLING_ORIGIN") + f"/app/{ws.pk}/#billing",
        })

    result = respond(display)
    if result.status_code >= 400:
        return render(request, "saas/billing_error.html",
                      {"code": result.status_code}, status=result.status_code)
    return result


class Paddle(Gateway):
    name = "PADDLE"
    key_prefix = "pdl_sdbx_apikey_"
    hook_prefix = "pdl_ntfset_"
    price_prefix = "pri_"

    def request(self, method, path, body=None):
        response = requests.request(
            method, "https://sandbox-api.paddle.com" + path, json=body,
            headers={"Authorization": "Bearer " + self.key, "Paddle-Version": "1"},
            timeout=(2, 4), allow_redirects=False,
        )
        if response.status_code not in (200, 201):
            raise requests.RequestException("Sandbox API call rejected")
        return response.json()["data"]

    def current(self, account):
        key = identifier(account.checkout_id, "txn_")
        row = self.request("GET", "/transactions/" + key)
        require(row["id"] == key and row["customer_id"] == account.customer
                and row["collection_mode"] == "automatic")
        return row

    def terminal(self, account):
        current = self.current(account)
        return current["status"] == "canceled" and current["subscription_id"] is None

    def checkout(self, account, price, back):
        target, _ = paddle_target()
        if account.checkout_id:
            row = self.current(account)
            if row["status"] not in ("draft", "ready"):
                raise Conflict
        else:
            body = {"collection_mode": "automatic", "checkout": {"url": target},
                    "items": [{"price_id": price, "quantity": 1}]}
            if account.customer:
                body["customer_id"] = account.customer
            row = self.request("POST", "/transactions", body)
        txn = identifier(row["id"], "txn_")
        url = trusted_url(row["checkout"]["url"], {urlsplit(target).netloc})
        require(url.split("?")[0].rstrip("/") == target
                and urlsplit(url).query == "_ptxn=" + txn and not urlsplit(url).fragment)
        return txn, url

    def portal(self, account, back):
        customer = identifier(account.customer, "ctm_")
        portal = self.request("POST", f"/customers/{customer}/portal-sessions",
                              {"subscription_ids": [account.subscription]})
        return trusted_url(portal["urls"]["general"]["overview"],
                           {"sandbox-customer-portal.paddle.com", "customer-portal.paddle.com"})

    def subscription(self, sub):
        row = self.request("GET", "/subscriptions/" + identifier(sub, "sub_"))
        require(row["id"] == sub)
        return row

    def change(self, account, action, price):
        sub = self.subscription(account.subscription)
        require(sub["customer_id"] == account.customer)
        path = "/subscriptions/" + sub["id"]
        if action == "cancel":
            self.request("POST", path + "/cancel", {"effective_from": "next_billing_period"})
        elif action == "resume":
            require((sub.get("scheduled_change") or {}).get("action") == "cancel")
            self.request("PATCH", path, {"scheduled_change": None})
        else:
            item, = sub["items"]
            require(item["quantity"] == 1 and item["price"]["id"] in self.prices)
            require(sub["status"] == "active" and not sub.get("scheduled_change"))
            if price == item["price"]["id"]:
                return
            self.request("PATCH", path, {
                "items": [{"price_id": price, "quantity": 1}],
                "proration_billing_mode": "prorated_immediately", "on_payment_failure": "prevent_change",
            })

    def verify(self, raw, headers):
        header = headers.get("Paddle-Signature", "")
        require(len(header) < 4096)
        parts = header.split(";")
        times = [p[3:] for p in parts if p.startswith("ts=")]
        require(len(times) == 1 and times[0].isdigit() and abs(time.time() - int(times[0])) <= 5)
        mac = hmac.digest(self.secret.encode(), times[0].encode() + b":" + raw, "sha256").hex()
        require(any(hmac.compare_digest(mac, p[3:]) for p in parts if p.startswith("h1=")))
        event = json.loads(raw)
        kind, data = event["event_type"], event["data"]
        checkout_id, invoice = "", ()
        if kind in ("adjustment.created", "adjustment.updated"):
            if data["action"] != "refund":
                return None
            return RefundNotice(identifier(event["event_id"], "evt_"), kind,
                                timestamp(event["occurred_at"]), identifier(data["id"], "adj_"),
                                data["reason"].removeprefix("Requested refund "))
        if kind in {"transaction.completed", "transaction.payment_failed"}:
            paid = kind == "transaction.completed"
            txn = identifier(data["id"], "txn_")
            checkout_id = txn if paid else ""
            sub = data["subscription_id"]
            if not sub:
                return None
            amount = data["details"]["totals"]["grand_total"]
            require(isinstance(amount, str) and amount.isdigit())
            invoice = (txn, "paid" if paid else "failed", int(amount), data["currency_code"])
        elif kind in {"subscription." + op for op in
                      ("created", "updated", "activated", "canceled", "paused", "resumed",
                       "past_due", "trialing")}:
            sub = data["id"]
        else:
            return None
        return Notice(identifier(event["event_id"], "evt_"), kind, timestamp(event["occurred_at"]),
                      identifier(sub, "sub_"), identifier(data["customer_id"], "ctm_"),
                      checkout_id, invoice)


def gateway(provider):
    if provider not in ("stripe", "paddle"):
        raise Invalid
    return Stripe() if provider == "stripe" else Paddle()


def offerings():
    """Return public selector tuples only. No API reads or secret values."""
    result = []
    for provider in ("stripe", "paddle"):
        try:
            configured_url("BILLING_ORIGIN")
            if provider == "paddle":
                paddle_target()
            api = gateway(provider)
        except (Disabled, Invalid, ValueError):
            continue
        result.extend((provider, plan, interval) for plan, interval in api.prices.values())
    return result


def capacity(ws, plan):
    caps = limits(Workspace(plan=plan, state="active"))
    members = Membership.objects.filter(workspace=ws).count()
    invited = Invitation.objects.filter(workspace=ws, expires__gt=timezone.now()).count()
    if members + invited > caps["seats"] or Monitor.objects.filter(workspace=ws).count() > caps["watches"]:
        raise Conflict


def retired(checkout_id):
    return "checkout:retired:" + hashlib.sha256(checkout_id.encode()).hexdigest()


def record_invoice(ws, provider, notice):
    if not notice.invoice:
        return
    ref, status, amount, currency = notice.invoice
    require(type(amount) is int and 0 <= amount < 2 ** 63
            and re.fullmatch("[A-Za-z]{3}", currency))
    row, new = Invoice.objects.select_for_update().get_or_create(
        provider=provider, external_id=ref,
        defaults=dict(workspace=ws, status=status, amount_minor=amount,
                      currency=currency.lower(), occurred_at=notice.occurred))
    if not new:
        require(row.workspace_id == ws.pk and row.currency == currency.lower())
        if row.status == "paid":
            require(status == "failed" or row.amount_minor == amount)
        elif status == "paid" or notice.occurred > row.occurred_at:
            row.status, row.amount_minor, row.occurred_at = status, amount, notice.occurred
            row.save()


def apply_subscription(ws, account, api, notice, row):
    """Only authenticated reads of current provider state can change access."""
    status = row["status"]
    due = None
    if account.provider == "stripe":
        require(row["customer"] == notice.customer)
        items = row["items"]["data"]
        ending = row["cancel_at_period_end"]
        if items:
            due = items[0].get("current_period_end")
        if row.get("pause_collection"):
            status = "paused"
    else:
        require(row["customer_id"] == notice.customer)
        items = row["items"]
        ending = (row.get("scheduled_change") or {}).get("action") == "cancel"
        due = (row.get("current_billing_period") or {}).get("ends_at")
    state = {"trialing": "trial", "active": "canceling" if ending else "active",
             "past_due": "past_due", "paused": "unpaid", "incomplete": "unpaid",
             "incomplete_expired": "expired", "unpaid": "unpaid", "canceled": "canceled"}[status]
    if state in ("trial", "active", "canceling"):
        item, = items
        price = item["price"]["id"]
        require(item["quantity"] == 1 and price in api.prices)
        if account.pending_price:
            require(price == account.pending_price)
        plan, interval = api.prices[price]
        if plan != ws.plan:
            capacity(ws, plan)
        ws.plan, account.interval = plan, interval
        ws.until = timestamp(due)
    if state == "past_due":
        # An incomplete first payment must not unlock a paid plan.
        if ws.state in ("active", "canceling"):
            ws.grace = min(timezone.now(), notice.occurred) + timedelta(days=3)
        elif ws.state != "past_due":
            ws.grace = None
    else:
        ws.grace = None
    ws.state = state
    ws.save(update_fields=["plan", "state", "until", "grace"])
    account.subscription, account.customer = notice.subscription, notice.customer
    account.checkout_id, account.pending_price = None, ""
    account.synced_at = max(notice.occurred, account.synced_at or notice.occurred)
    account.save()


@transaction.atomic
def reconcile(provider, api, notice, digest):
    if notice.occurred > timezone.now() + timedelta(minutes=5):
        raise Invalid
    keys = {"provider": provider}
    if notice.checkout_id:
        keys["checkout_id"] = notice.checkout_id
        # Only Paddle reuses the checkout event type for recurring invoices.
        if provider == "paddle" and not BillingAccount.objects.filter(**keys).exists():
            keys = {"provider": provider, "subscription": notice.subscription}
    else:
        keys["subscription"] = notice.subscription
    candidate = BillingAccount.objects.filter(**keys).values_list("workspace_id", flat=True).first()
    if not candidate:
        prior = BillingEvent.objects.filter(provider=provider, external_id=notice.event_id).first()
        if prior:
            require(prior.digest == digest)
            return
        raise Conflict
    ws = Workspace.objects.select_for_update().get(pk=candidate)
    account = BillingAccount.objects.select_for_update().get(workspace=ws)
    event, created = BillingEvent.objects.get_or_create(
        provider=provider, external_id=notice.event_id,
        defaults=dict(digest=digest, kind=notice.kind, occurred_at=notice.occurred, account=account))
    require(event.account_id == account.pk and event.digest == digest)
    if not created:
        return
    require(account.provider == provider and account.customer in (None, notice.customer))
    binding = bool(account.checkout_id and notice.checkout_id == account.checkout_id)
    if notice.checkout_id and Audit.objects.filter(
            workspace=ws, action=retired(notice.checkout_id)).exists():
        raise Conflict
    if not binding and (account.subscription != notice.subscription
                        or (provider == "stripe" and notice.checkout_id)):
        raise Conflict
    record_invoice(ws, provider, notice)
    if ws.state == "suspended" or (account.checkout_id and not binding):
        return
    if not binding and account.synced_at and notice.occurred < account.synced_at:
        return
    # A checkout can bind only the exact session/transaction we created.
    # Equal timestamps are common. Re-read the current provider state under lock.
    row = api.subscription(notice.subscription)
    apply_subscription(ws, account, api, notice, row)
    from .jobs import enqueue
    receipt = Invoice.objects.filter(workspace=ws, occurred_at=notice.occurred).exists()
    user = ws.membership_set.get(user=ws.owner)
    enqueue(user, "payment" if receipt else "subscription", str(event.pk))


def respond(operation):
    try:
        response = operation()
    except Disabled:
        return HttpResponse(status=503)
    except (IntegrityError, Conflict):
        return HttpResponse(status=409)
    except (stripe.StripeError, requests.RequestException):
        return HttpResponse(status=502)
    except (Invalid, ValueError, TypeError, KeyError, OverflowError, IndexError,
            AttributeError, RequestDataTooBig, OSError):
        return HttpResponse(status=400)
    response["Cache-Control"] = "no-store"
    response["Referrer-Policy"] = "no-referrer"
    return response


def customer_response(request, workspace_id, operation):
    response = respond(operation)
    if response.status_code >= 400:
        from django.shortcuts import render
        return render(request, "saas/billing_error.html", {
            "code": response.status_code, "workspace": workspace_id
        }, status=response.status_code)
    return response


def owner(request, workspace_id):
    ws = member(request.user, workspace_id, action="billing", lock=True)
    if ws.owner_id != request.user.pk or ws.state == "suspended":
        raise PermissionDenied
    return ws


@login_required
@require_POST
def checkout(request, workspace_id):
    @transaction.atomic
    def create():
        ws = owner(request, workspace_id)
        if ws.plan == "enterprise" or ws.state not in ("trial", "expired", "canceled"):
            raise Conflict
        provider = request.POST.get("provider", "stripe")
        api = gateway(provider)
        price = api.price(request.POST)
        account, _ = BillingAccount.objects.select_for_update().get_or_create(
            workspace=ws, defaults={"provider": provider})
        renewing_trial = (not account.subscription and api.prices[price][0] == ws.plan
                          and ws.state in ("expired", "trial") and ws.until <= timezone.now())
        if not renewing_trial:
            capacity(ws, api.prices[price][0])
        if (account.provider != provider or account.pending_price not in ("", price)
                or (account.subscription and ws.state == "trial")):
            raise Conflict
        back = configured_url("BILLING_ORIGIN") + f"/app/{ws.pk}/"
        account.checkout_id, url = api.checkout(account, price, back)
        if Audit.objects.filter(workspace=ws, action=retired(account.checkout_id)).exists():
            raise Conflict
        account.pending_price = price
        account.save()
        return HttpResponseRedirect(url)
    return customer_response(request, workspace_id, create)


@login_required
@require_POST
def portal(request, workspace_id):
    @transaction.atomic
    def open_portal():
        ws = owner(request, workspace_id)
        account = BillingAccount.objects.select_for_update().filter(workspace=ws).first()
        if not account:
            raise Conflict
        action = request.POST.get("action", "manage")
        back = configured_url("BILLING_ORIGIN") + f"/app/{ws.pk}/"
        api = gateway(account.provider)
        if action == "refresh_checkout":
            if (not account.checkout_id or not account.pending_price
                    or request.POST.get("checkout_id") != account.checkout_id
                    or not api.terminal(account)):
                raise Conflict
            Audit.objects.create(workspace=ws, actor=request.user, action=retired(account.checkout_id))
            account.checkout_id, account.pending_price = None, ""
            account.save(update_fields=["checkout_id", "pending_price"])
            return HttpResponseRedirect(back)
        if not account.customer or not account.subscription:
            raise Conflict
        if action == "manage":
            return HttpResponseRedirect(api.portal(account, back))
        allowed = {"active": {"cancel", "change"}, "canceling": {"resume"}}
        if action not in allowed.get(ws.state, set()) or ws.plan == "enterprise":
            raise Conflict
        price = api.price(request.POST) if action == "change" else None
        if price:
            capacity(ws, api.prices[price][0])
        api.change(account, action, price)
        return HttpResponseRedirect(back)
    return customer_response(request, workspace_id, open_portal)


@csrf_exempt
@require_POST
def webhook(request, provider):
    def process():
        api = gateway(provider)
        raw = request.body
        require(0 < len(raw) <= 512 * 1024)
        notice = api.verify(raw, request.headers)
        if isinstance(notice, RefundNotice):
            from .refunds import reconcile_refund
            reconcile_refund(provider, api, notice, hashlib.sha256(raw).hexdigest())
        elif notice is not None:
            reconcile(provider, api, notice, hashlib.sha256(raw).hexdigest())
        return HttpResponse(status=204)
    return respond(process)
