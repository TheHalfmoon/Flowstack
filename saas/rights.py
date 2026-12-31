"""Data rights stay available after the paid term. No public deletion endpoint."""
import json
import os
import uuid
from pathlib import Path
from django.conf import settings
from django.contrib.auth.models import User
from django.db import transaction
from django.utils.timezone import now

from .review_models import PublishingPreference
from .models import (BillingAccount, BillingEvent, Delivery, Inquiry, Invitation,
                     Invoice, Membership, Organization, Refund, Workspace, ReportFollow)
from .services import audit, authorize, member, verified


def personal(user):
    authorize(verified(user))
    return dict(email=user.email, first_name=user.first_name, last_name=user.last_name,
        joined=user.date_joined,
        memberships=list(Membership.objects.filter(user=user).values(
            "workspace_id", "role", "digest", "alerts", "language", "private")),
        report_updates=list(ReportFollow.objects.filter(user=user).values(
            "language", "requested", "confirmed", "expires", "revoked", "notified_through")),
        history=list(Delivery.objects.filter(recipient__user=user).values(
            "workspace_id", "kind", "state", "created", "sent")))


@transaction.atomic
def portable(user, wid):
    ws = member(user, wid, "export", True)
    audit(ws, user, "portability")
    return dict(workspace=str(ws.pk), name=ws.name, domain=ws.domain, plan=ws.plan,
        state=ws.state, until=ws.until, created=ws.created, revision=ws.revision,
        brands=ws.brand_data,
        publishing_preferences=PublishingPreference.objects.filter(workspace=ws).values(
            "account", "audience", "disclosure", "synthetic", "revision").first(),
        draft_reviews=list(ws.draftreview_set.values(
            "id", "caption", "due", "approved_revision", "approved_at", "canceled_at")),
        events=list(ws.observation_set.filter(expires__gt=now()).values(
            "event", "ref", "acquired", "expires", "seq")),
        targets=list(ws.monitor_set.values("provider", "target", "interval", "last_success")),
        metrics=list(ws.snapshot_set.filter(expires__gt=now()).values(
            "day", "value", "url", "acquired", "expires", "ref")),
        refunds=list(Refund.objects.filter(invoice__workspace=ws).values(
            "id", "status", "amount_minor", "invoice__currency", "created", "updated")),
        invoices=list(ws.invoice_set.values("occurred_at", "amount_minor", "currency", "status")))


def append_marker(kind, identifier):
    path = settings.FLOW_ERASURE_LOG
    if not path:
        raise ValueError("missing_journal")
    data = json.dumps([kind, identifier], separators=(",", ":")).encode() + b"\n"
    # Preprovision outside the database backup set. A missing log is a hard stop.
    fd = os.open(path, os.O_APPEND | os.O_WRONLY | getattr(os, "O_BINARY", 0))
    try:
        if os.write(fd, data) != len(data):
            raise OSError("incomplete marker")
        os.fsync(fd)
    finally:
        os.close(fd)


def drop_workspace(ws):
    org = ws.organization_id
    BillingEvent.objects.filter(account__workspace=ws).delete()
    Invoice.objects.filter(workspace=ws).delete()
    BillingAccount.objects.filter(workspace=ws).delete()
    ws.delete()
    if not Workspace.objects.filter(organization_id=org).exists():
        Organization.objects.filter(pk=org).delete()


@transaction.atomic
def erase(user, wid):
    ws = member(user, wid, "erase", True)
    account = BillingAccount.objects.filter(workspace=ws).first()
    if (Refund.objects.filter(invoice__workspace=ws, status__in=Refund.RESERVED).exists() or
            ws.state not in ("trial", "expired", "canceled") or
            account and (account.pending_price or account.subscription and ws.state != "canceled")):
        raise ValueError("cancel_first")
    append_marker("workspace", str(ws.pk))
    drop_workspace(ws)


def drop_user(user):
    from allauth.account.models import EmailAddress
    addresses = EmailAddress.objects.filter(user=user, verified=True).values_list("email", flat=True)
    for email in addresses:
        Invitation.objects.filter(email__iexact=email).delete()
        Inquiry.objects.filter(email__iexact=email).delete()
    user.delete()


@transaction.atomic
def delete_account(user):
    authorize(verified(user) and not user.is_staff)
    current = User.objects.select_for_update().get(pk=user.pk)
    if Workspace.objects.filter(owner=current).exists():
        raise ValueError("ownership")
    append_marker("account", [current.pk, current.date_joined.isoformat()])
    drop_user(current)


@transaction.atomic
def reconcile(lines):
    """Run offline before workers. Preserve legitimate owners pending manual reconciliation."""
    accounts, spaces = [], set()
    for line in lines:
        if not line.endswith("\n"):
            raise ValueError("truncated_marker")
        kind, key = json.loads(line)
        if kind == "workspace":
            spaces.add(uuid.UUID(key))
        elif kind == "account" and len(key) == 2 and type(key[0]) is int:
            accounts.append(key)
        else:
            raise ValueError("invalid_marker")
    for ws in Workspace.objects.filter(pk__in=spaces):
        drop_workspace(ws)
    for pk, joined in accounts:
        user = User.objects.filter(pk=pk, date_joined=joined).first()
        if user:
            if Workspace.objects.filter(owner=user).exists():
                raise ValueError("restore_requires_ownership_review")
            drop_user(user)
    Delivery.objects.filter(state__in=["pending", "sending"]).update(state="suppressed")
    # Restored monitors require a new approval. Terminate stale leases and client connections.
    from .models import Connection, Monitor, PendingConsent
    from django.contrib.sessions.models import Session
    Monitor.objects.update(paused=True, lease=None, lease_end=None)
    Membership.objects.update(alerts=False, digest="off")
    ReportFollow.objects.filter(revoked__isnull=True).update(revoked=now())
    PendingConsent.objects.all().delete()
    Connection.objects.all().delete()
    Session.objects.all().delete()
