"""Owner reservations, independent approval and sandbox reconciliation."""
from datetime import timedelta
import os
import re
from uuid import UUID

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponseRedirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import billing as b
from .commerce import BillingAccount, BillingEvent, Invoice, Refund
from .models import Audit, Workspace
from .operations_log import OperatorAction
from .services import verified


def ensure(condition):
    if not condition:
        raise b.Conflict


def stripe_refund(api, account, invoice, refund, remote):
    """One settled payment intent. Refuse split tenders and out-of-band payments."""
    sdk = api.api()
    ref = b.identifier(invoice.external_id, "in_")
    doc = sdk.invoices.retrieve(ref).to_dict()
    ensure(doc["id"] == ref and doc["livemode"] is False and doc["status"] == "paid"
           and doc["customer"] == account.customer and doc["amount_paid"] == invoice.amount_minor
           and doc["currency"] == invoice.currency)
    sub = b.identifier(doc["parent"]["subscription_details"]["subscription"], "sub_")
    payments = sdk.invoice_payments.list({"invoice": ref, "status": "paid", "limit": 2}).to_dict()
    ensure(payments["has_more"] is False and len(payments["data"]) == 1)
    payment = payments["data"][0]
    ensure(payment["invoice"] == ref and payment["livemode"] is False
           and payment["amount_paid"] == invoice.amount_minor and payment["status"] == "paid"
           and payment["currency"] == invoice.currency and payment["payment"]["type"] == "payment_intent")
    intent = b.identifier(payment["payment"]["payment_intent"], "pi_")
    if remote:
        row = sdk.refunds.retrieve(b.identifier(remote, "re_")).to_dict()
    else:
        refund.dispatch_started = True
        row = sdk.refunds.create({
            "payment_intent": intent, "amount": refund.amount_minor, "reason": "requested_by_customer",
            "metadata": {"flow_refund": str(refund.pk)},
        }, options={"idempotency_key": "refund-" + str(refund.pk)}).to_dict()
    ensure(row["object"] == "refund" and row["metadata"]["flow_refund"] == str(refund.pk)
           and row["payment_intent"] == intent and row["amount"] == refund.amount_minor
           and row["currency"] == invoice.currency)
    state = {"pending": "pending", "requires_action": "pending", "succeeded": "succeeded",
             "failed": "failed", "canceled": "failed"}[row["status"]]
    return b.identifier(row["id"], "re_"), state, sub


def paddle_refund(api, account, invoice, refund, remote):
    ref = b.identifier(invoice.external_id, "txn_")
    doc = api.request("GET", "/transactions/" + ref)
    ensure(doc["status"] == "completed" and doc["id"] == ref
           and doc["customer_id"] == account.customer
           and doc["currency_code"] == invoice.currency.upper()
           and doc["details"]["totals"]["grand_total"] == str(invoice.amount_minor))
    sub = b.identifier(doc["subscription_id"], "sub_")
    reason = "Requested refund " + str(refund.pk)
    if remote:
        rows = api.request("GET", "/adjustments?id=" + b.identifier(remote, "adj_"))
        ensure(len(rows) == 1)
        row = rows[0]
    else:
        body = {"transaction_id": ref, "action": "refund", "reason": reason, "type": "full"}
        if refund.amount_minor < invoice.amount_minor:
            # Do not guess tax allocation or split amounts across multiple items.
            lines = doc["details"]["line_items"]
            ensure(len(lines) == 1 and doc["details"]["totals"]["tax"] == "0")
            item = b.identifier(lines[0]["id"], "txnitm_")
            body.update(type="partial", items=[{"item_id": item, "type": "partial",
                                                "amount": str(refund.amount_minor)}])
        refund.dispatch_started = True
        row = api.request("POST", "/adjustments", body)
    ensure(row["action"] == "refund" and row["reason"] == reason and row["transaction_id"] == ref
           and row["customer_id"] == account.customer and row["currency_code"] == invoice.currency.upper()
           and row["totals"]["total"] == str(refund.amount_minor))
    state = {"pending_approval": "pending", "approved": "succeeded",
             "rejected": "failed", "reversed": "failed"}[row["status"]]
    return b.identifier(row["id"], "adj_"), state, sub


def locked(refund_id):
    """Same lock order as normal subscription handling, then invoice and refund."""
    keys = Refund.objects.filter(pk=refund_id).values_list("invoice__workspace_id", "invoice_id").first()
    ensure(keys)
    ws = Workspace.objects.select_for_update().get(pk=keys[0])
    account = BillingAccount.objects.select_for_update().filter(workspace=ws).first()
    invoice = Invoice.objects.select_for_update().get(pk=keys[1], workspace=ws)
    refund = Refund.objects.select_for_update().get(pk=refund_id, invoice=invoice)
    ensure(account and account.customer and account.provider == invoice.provider == refund.provider)
    ensure(invoice.status == "paid" and invoice.available_minor >= 0)
    return ws, account, invoice, refund


@login_required
@require_POST
def request_refund(request, workspace_id):
    @transaction.atomic
    def reserve():
        ws = b.owner(request, workspace_id)
        body = request.POST
        for key in ("invoice_id", "amount_minor"):
            b.require(re.fullmatch("[1-9][0-9]{0,17}", body.get(key, "")))
        amount = int(body["amount_minor"])
        request_id = UUID(body.get("request_id", ""))
        b.require(request_id.version == 4)
        account = BillingAccount.objects.select_for_update().filter(workspace=ws).first()
        ensure(account and account.customer)
        doc = Invoice.objects.select_for_update().filter(
            workspace=ws, pk=int(body["invoice_id"]), provider=account.provider, status="paid").first()
        ensure(doc)
        prior = Refund.objects.filter(pk=request_id).first()
        if prior:
            ensure(prior.invoice_id == doc.pk and prior.amount_minor == amount
                   and prior.requested_by_id == request.user.pk)
        else:
            ensure(amount <= doc.available_minor)
            Refund.objects.create(pk=request_id, invoice=doc, provider=doc.provider,
                                  requested_by=request.user, amount_minor=amount)
            Audit.objects.create(workspace=ws, actor=request.user, action="refund:requested:" + str(request_id))
        return HttpResponseRedirect(f"/app/{ws.pk}/#billing")
    return b.customer_response(request, workspace_id, reserve)


def sandbox():
    if os.getenv("FLOW_SANDBOX_REFUNDS") != "1" or os.getenv("FLOW_BILLING_MODE") != "sandbox":
        raise b.Disabled


def settle(api, locked_rows, remote):
    ws, account, invoice, refund = locked_rows
    ensure(refund.status in ("submitting", "pending", "uncertain", "succeeded", "failed"))
    ensure(not refund.external_id or remote == refund.external_id)
    ensure(remote or refund.status == "submitting")
    provider = {"stripe": stripe_refund, "paddle": paddle_refund}[refund.provider]
    ref, status, sub = provider(api, account, invoice, refund, remote)
    ensure(not remote or ref == remote)
    if refund.status in ("succeeded", "failed"):
        ensure(status == refund.status or (refund.status == "succeeded" and status == "failed"))
    if refund.status != status or refund.external_id != ref:
        refund.external_id, refund.status = ref, status
        refund.save(update_fields=["external_id", "status", "updated"])
        Audit.objects.create(workspace=ws, action=f"refund:{status}:{refund.pk}")
    # A refund does not terminate a subscription or reset usage. Refresh current access
    # only from the authoritative subscription, never from an older invoice's plan.
    if (sub == account.subscription and ws.state != "suspended" and not account.checkout_id
            and status in ("succeeded", "failed")):
        notice = b.Notice("", "refund", timezone.now(), sub, account.customer)
        b.apply_subscription(ws, account, api, notice, api.subscription(sub))


def operator(user):
    if not (verified(user) and user.is_staff and user.has_perm("saas.operate")):
        raise PermissionDenied


@transaction.atomic
def decide(user, refund_id, action, reason, remote):
    operator(user)
    ws, account, invoice, refund = rows = locked(refund_id)
    if user.pk in (refund.requested_by_id, ws.owner_id):
        raise PermissionDenied
    b.require(5 <= len(reason) <= 160 and reason.isprintable())
    before = refund.status
    if action in ("approve", "reject"):
        ensure(before == "requested" and not remote)
        if action == "approve":
            sandbox()
            b.gateway(account.provider)
        refund.status = "submitting" if action == "approve" else "rejected"
        refund.save(update_fields=["status", "updated"])
    elif action == "refresh":
        sandbox()
        ensure(not remote or refund.external_id in (None, remote))
        ensure(remote or refund.external_id)
        settle(b.gateway(account.provider), rows, remote or refund.external_id)
    else:
        raise b.Invalid
    OperatorAction.objects.create(actor=user, action="refund:" + action, target=str(refund.pk),
                                  before=before, after=refund.status, reason=reason)


@login_required
@require_POST
def review(request, refund_id):
    def process():
        action = request.POST.get("action")
        decide(request.user, refund_id, action, request.POST.get("reason", "").strip(),
               request.POST.get("external_id", ""))
        if action == "approve":
            # The submitting marker must survive a provider timeout or worker interruption.
            rows = None
            try:
                with transaction.atomic():
                    rows = locked(refund_id)
                    ensure(rows[-1].status == "submitting")
                    operator(request.user)
                    if request.user.pk == rows[0].owner_id:
                        raise PermissionDenied
                    sandbox()
                    settle(b.gateway(rows[1].provider), rows, None)
            except Exception:
                attempted = rows is None or getattr(rows[-1], "dispatch_started", False)
                Refund.objects.filter(pk=refund_id, status="submitting").update(
                    status="uncertain" if attempted else "requested", updated=timezone.now())
                raise
        return HttpResponseRedirect("/operations/?tab=overview")
    return b.respond(process)


@transaction.atomic
def reconcile_refund(provider, api, notice, digest):
    sandbox()
    b.require(notice.occurred <= timezone.now() + timedelta(minutes=5))
    try:
        refund_id = UUID(notice.correlation)
    except (ValueError, TypeError, AttributeError):
        raise b.Conflict from None
    rows = locked(refund_id)
    account, refund = rows[1], rows[-1]
    ensure(provider == refund.provider)
    event, created = BillingEvent.objects.get_or_create(
        provider=provider, external_id=notice.event_id,
        defaults=dict(account=account, digest=digest, kind=notice.kind, occurred_at=notice.occurred))
    b.require(event.account_id == account.pk and event.digest == digest)
    if created:
        settle(api, rows, notice.remote)
