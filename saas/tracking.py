"""Consented, time-limited evidence. Non-public sources stay on workspace screens."""
from datetime import datetime, timedelta
from urllib.parse import urlsplit
from django.db import transaction
from django.utils.timezone import now
import ledger
from . import channels
from .models import Signal, Membership, Monitor
from .services import member, authorize, audit, limits, over_capacity, Limit


@transaction.atomic
def follow(user, wid, provider, target, hours):
    from .jobs import enabled
    ws = member(user, wid, "monitor", True)
    if (not enabled() or not target or len(target) > 180 or hours not in (24, 48, 168)
            or not channels.permitted(provider, target, ws.pk)):
        raise ValueError("source_disabled")
    if over_capacity(ws) or ws.monitor_set.count() >= limits(ws)["watches"]:
        raise Limit("capacity")
    if ws.monitor_set.filter(provider=provider, target=target).exists():
        raise ValueError("duplicate")
    actor = Membership.objects.get(workspace=ws, user=user)
    audit(ws, user, "monitor:source_consent")
    return Monitor.objects.create(workspace=ws, approver=actor, provider=provider,
                                  target=target, interval=hours)


def record(ws, monitor, rows):
    authorize(ws.pk == monitor.workspace_id and
              channels.permitted(monitor.provider, monitor.target, ws.pk))
    if not isinstance(rows, list) or len(rows) > 250:
        raise ValueError("invalid_batch")
    at = now()
    caps = limits(ws)
    tally = (ws.observation_set.count()+ws.snapshot_set.count()
             +Signal.objects.filter(monitor__workspace=ws).count())
    added = 0
    for item in rows:
        try:
            url = urlsplit(item["url"])
            expires = datetime.fromisoformat(item["expires_at"])
            seen = datetime.fromisoformat(item["observed_at"])
            value = item["value"]
            if (item["provider"] != monitor.provider or item["target"] != monitor.target
                    or not item["id"] or url.scheme != "https" or not url.hostname or url.username
                    or expires <= at or seen > at+timedelta(minutes=1)
                    or (value is not None and (type(value) is not int or abs(value) >= 2**53))):
                raise ValueError("invalid_signal")
            if item.get("published_at"):
                if datetime.fromisoformat(item["published_at"]) > at+timedelta(minutes=1):
                    raise ValueError("invalid_time")
        except (KeyError, TypeError, AttributeError, OverflowError):
            raise ValueError("invalid_signal") from None
        # News stories do not become new evidence just because polling time changed.
        # Numeric series retain one reading per scheduled interval.
        stable = {k:v for k,v in item.items() if k not in ("observed_at", "expires_at")}
        ref = ledger.digest([stable, None if value is None else monitor.due.isoformat()])
        if monitor.signal_set.filter(ref=ref).exists():
            continue
        if tally+added >= caps["storage"]:
            raise Limit("storage")
        monitor.signal_set.create(ref=ref, data=item, expires=min(expires, at+timedelta(days=caps["days"])))
        added += 1
    return added


def active(ws, public_only=False):
    from .jobs import enabled
    if not enabled():
        return []
    items = Signal.objects.filter(monitor__workspace=ws, monitor__approver__workspace=ws,
        monitor__paused=False, expires__gt=now()).select_related("monitor").order_by("-acquired", "-pk")
    if public_only:
        items = items.filter(monitor__provider="news")
    validated = {}
    result = []
    for item in items:
        m = item.monitor
        if m.pk not in validated:
            validated[m.pk] = channels.permitted(m.provider, m.target, ws.pk)
        if validated[m.pk]:
            result.append(item)
    return result


def purge():
    Signal.objects.filter(expires__lte=now()).delete()
    for m in Monitor.objects.exclude(provider__in=["wikimedia", "news"]).iterator():
        if not channels.permitted(m.provider, m.target, m.workspace_id):
            with transaction.atomic():
                Monitor.objects.filter(pk=m.pk).update(paused=True, lease=None, lease_end=None)
                m.signal_set.all().delete()
