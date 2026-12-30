"""Explicitly consented Slack payloads for a test-only, in-memory transport."""

from dataclasses import dataclass
from datetime import datetime, timedelta
import re
from uuid import UUID

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils.timezone import is_aware, now

from .jobs import enabled
from .models import Delivery, Membership, Monitor, Receipt, Scan, Snapshot, Workspace
from .providers import _topic
from .services import Limit, audit, available, member


@dataclass(frozen=True)
class Consent:
    workspace: UUID
    membership: int
    generation: UUID
    kind: str
    monitor: int
    monitor_generation: UUID
    team: str
    channel: str
    issued: datetime
    expires: datetime


def _route(d, at):
    """A user opt-in never grants workspace channel or evidence rights by itself."""
    grants = getattr(settings, "FLOW_SLACK_CONSENTS", ())
    if not isinstance(grants, (tuple, list)):
        return
    matches = [g for g in grants if isinstance(g, Consent) and
               (g.workspace, g.membership, g.generation, g.kind) ==
               (d.workspace_id, d.recipient_id, d.generation, d.kind)]
    if len(matches) != 1:
        return
    grant, = matches
    if not all(isinstance(t, datetime) and is_aware(t) for t in (grant.issued, grant.expires)):
        return
    if not grant.issued <= d.created <= d.sent <= at < grant.expires:
        return
    if not (isinstance(grant.team, str) and re.fullmatch(r"T[A-Z0-9]{8,31}", grant.team)
            and isinstance(grant.channel, str) and re.fullmatch(r"C[A-Z0-9]{8,31}", grant.channel)):
        return
    if (grant.workspace, grant.team, grant.channel) in getattr(settings, "FLOW_SLACK_CHANNELS", ()):
        return grant


def _prepare(d, ws, at):
    grant = _route(d, at)
    if not grant or not available(ws) or not enabled():
        return
    p = Membership.objects.select_for_update().filter(
        pk=d.recipient_id, workspace=ws, generation=d.generation, language=d.language,
    ).first()
    if not p or (not p.alerts if d.kind == "alert" else p.digest != d.kind):
        return
    member(p.user, ws.pk, "view")
    if not Receipt.objects.filter(
        workspace=ws, actor=p, key=f"delivery.{d.pk}", operation="digest", surface="worker",
        settled=True, meters=["reports"],
    ).exists():
        return
    monitor = Monitor.objects.select_for_update().filter(
        workspace=ws, approver__workspace=ws, pk=grant.monitor, generation=grant.monitor_generation,
        provider="wikimedia", paused=False, failures=0, last_success__lte=d.sent,
    ).first()
    if not monitor:
        return
    member(monitor.approver.user, ws.pk, "monitor")
    last = Scan.objects.filter(workspace=ws, monitor=monitor).order_by("-acquired", "-pk").first()
    if (not last or last.outcome != "ok" or last.acquired > d.sent
            or at - last.acquired > timedelta(hours=monitor.interval + 6)):
        return
    pair = list(Snapshot.objects.select_for_update().filter(
        workspace=ws, monitor=monitor, acquired__lte=d.sent, day__lt=at.date(), expires__gt=at,
    ).order_by("-day")[:2])
    if len(pair) != 2:
        return
    b, a = pair
    if (b.day - a.day != timedelta(days=1) or last.acquired.date() - b.day > timedelta(days=2)
            or a.ref == b.ref or not a.ref or not b.ref):
        return
    if d.kind == "alert" and (d.slot != f"{monitor.pk}.{b.day}" or b.value == a.value):
        return
    route = (ws.pk, monitor.pk, monitor.generation, grant.team, grant.channel)
    rights = getattr(settings, "FLOW_SLACK_EVIDENCE", ())
    if not all((*route, row.ref) in rights for row in pair):
        return

    language, title = _topic(monitor.target)
    heading = "مشاهدات مقالة ويكيبيديا" if d.language == "ar" else "Wikipedia article views"
    text = (f"{heading} · {language}:{title}\n"
            f"{a.day} · {a.value:,}\n{b.day} · {b.value:,}\nΔ {b.value - a.value:+,}")
    payload = {
        "channel": grant.channel, "text": text, "mrkdwn": False,
        "unfurl_links": False, "unfurl_media": False,
        "blocks": [{"type": "section", "text": {"type": "plain_text", "text": text}}],
    }
    return grant.team, payload


def dispatch(delivery_id):
    """Capture a single sandbox companion to an already settled, sent digest."""
    transport = getattr(settings, "FLOW_SLACK_TRANSPORT", None)
    if (getattr(settings, "TEST", False) is not True
            or getattr(settings, "FLOW_SLACK_SANDBOX", False) is not True
            or not callable(transport)):
        return "disabled"
    with transaction.atomic():
        parent = Delivery.objects.filter(
            pk=delivery_id, kind__in=("daily", "weekly", "alert"), state="sent",
        ).values_list("workspace_id", flat=True).first()
        ws = Workspace.objects.select_for_update().filter(pk=parent).first()
        if not ws:
            return "suppressed"
        at = now()
        d = Delivery.objects.select_for_update().filter(
            pk=delivery_id, workspace=ws, state="sent", kind__in=("daily", "weekly", "alert"),
            sent__gt=at - timedelta(minutes=5), sent__lte=at,
        ).first()
        if not d:
            return "suppressed"
        try:
            prepared = _prepare(d, ws, at)
        except (PermissionDenied, Limit, ValueError, TypeError):
            return "suppressed"
        if not prepared:
            return "suppressed"
        team, payload = prepared
        attempt, created = Delivery.objects.get_or_create(
            workspace=ws, recipient_id=d.recipient_id, generation=d.generation,
            kind="slack", slot=str(d.pk), defaults={"state": "sending", "language": d.language},
        )
        if not created:
            return "duplicate"

        # This callable is an in-memory test double only. No URL, HTTP client,
        # token or dynamic transport import is accepted from the application.
        try:
            ack = transport(team, payload)
            ok = (isinstance(ack, dict) and ack.get("ok") is True
                  and ack.get("channel") == payload["channel"])
        except Exception:
            ok = False
        attempt.state = "captured" if ok else "uncertain"
        attempt.save(update_fields=["state"])
        audit(ws, d.recipient.user, "slack.sandbox." + attempt.state)
        return attempt.state
