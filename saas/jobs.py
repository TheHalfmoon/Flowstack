"""Bounded jobs. No customer-supplied fetch URLs or real delivery targets."""
import uuid
from datetime import date, timedelta
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Q
from django.utils.timezone import now
from django.utils.translation import override

from . import providers, channels, tracking
from .models import (Monitor, Scan, Snapshot, Delivery, Membership, Observation,
                     Receipt, Invitation, Switch, Workspace)
from .services import (Limit, member, authorize, available, limits, reserve, settle, over_capacity,
                       release, audit, verified)


def enabled():
    return settings.FLOW_PUBLIC_DATA and not Switch.objects.filter(name="pause_data", enabled=True).exists()


def peers(user, wid, key):
    ws = member(user, wid, "monitor")
    if not enabled():
        raise ValueError("source_disabled")
    ws, _, r = reserve(user, wid, "monitor", "discover", ws.domain, key, "web", ["lookups"])
    if not r:
        return []
    try:
        result = providers.discover(ws.domain)
        settle(r, "monitor", lambda _: authorize(enabled()))
        return result
    except Exception:
        release(r)
        raise


@transaction.atomic
def follow(user, wid, target, hours=24):
    ws = member(user, wid, "monitor", True)
    if over_capacity(ws):
        raise Limit("capacity")
    if hours not in (24, 48, 168):
        raise ValueError("invalid_schedule")
    lang, title = providers._topic(target)
    label = lang + ":" + title
    active = Monitor.objects.filter(workspace=ws)
    if active.filter(target=label).exists():
        raise ValueError("already_monitored")
    if active.count() >= limits(ws)["watches"]:
        raise Limit("watches")
    if active.filter(due__lt=now()-timedelta(days=14)).exists():
        raise Limit("backlog")
    actor = Membership.objects.get(workspace=ws, user=user)
    audit(ws, user, "monitor:consent")
    return Monitor.objects.create(workspace=ws, approver=actor, target=label, interval=hours,
                                  provider="wikimedia")


@transaction.atomic
def stop(user, wid, mid):
    ws = member(user, wid, "monitor", True)
    Monitor.objects.filter(workspace=ws, pk=mid).delete()
    audit(ws, user, "monitor:withdraw")


def delta(m):
    """Two completed consecutive dates only. Failed scans invalidate the comparison."""
    last = Scan.objects.filter(monitor=m).order_by("-pk").first()
    if not last or last.outcome != "ok" or now()-last.acquired > timedelta(hours=m.interval+6):
        return None
    pair = list(Snapshot.objects.filter(workspace=m.workspace, monitor=m, expires__gt=now())
                .order_by("-day")[:2])
    if len(pair) < 2 or pair[0].day - pair[1].day != timedelta(days=1):
        return None
    after, before = pair
    return {"target": m.target, "before": before, "after": after,
            "change": after.value - before.value, "fetched": last.acquired}


def scan(mid):
    if not enabled():
        return "disabled"
    with transaction.atomic():
        stamp = now()
        m = Monitor.objects.select_for_update().filter(pk=mid, paused=False, due__lte=stamp).filter(
            Q(lease_end__isnull=True) | Q(lease_end__lte=stamp)).first()
        if not m:
            return "skipped"
        m.lease, m.lease_end = uuid.uuid4(), stamp + timedelta(minutes=5)
        m.save(update_fields=["lease", "lease_end"])
    binding = Monitor.objects.filter(pk=mid, workspace_id=m.workspace_id, lease=m.lease,
                                     generation=m.generation)
    r = None
    try:
        key = "scan." + m.generation.hex + "." + str(int(m.due.timestamp()))
        ws, actor, r = reserve(m.approver.user, m.workspace_id, "monitor", "scan",
                               m.target, key, "worker", ["lookups"])
        authorize(r and actor.pk == m.approver_id)
        news = m.provider != "wikimedia"
        rows = channels.collect(m) if news else providers.fetch(m.provider, m.target)
        def commit(fresh):
            current = binding.select_for_update().first()
            authorize(current and current.lease_end > now() and enabled())
            cap = limits(fresh)
            stories = []
            added = tracking.record(fresh, current, rows, stories) if news else 0
            count = (fresh.observation_set.count()+fresh.snapshot_set.count()
                     +tracking.Signal.objects.filter(monitor__workspace=fresh).count())
            for item in ([] if news else rows):
                day = date.fromisoformat(item["published_at"][:10])
                old = Snapshot.objects.filter(monitor=m, day=day).first()
                if old:
                    if old.value != item["value"]:
                        raise ValueError("revised_observation")
                    continue
                if count+added >= cap["storage"]:
                    raise Limit("storage")
                Snapshot.objects.create(workspace=fresh, monitor=m, day=day, value=item["value"],
                    ref=item["id"].removeprefix("wm-"), url=item["url"],
                    expires=now()+timedelta(days=cap["days"]))
                added += 1
            Scan.objects.create(workspace=fresh, monitor=m, outcome="ok" if rows else "empty",
                                created_count=added)
            binding.update(last_success=now(), failures=0, due=now()+timedelta(hours=m.interval),
                           lease=None, lease_end=None)
            if news:
                if stories:
                    # One alert per poll. Bind it to the latest newly published story.
                    _, ref = max(stories)
                    for who in Membership.objects.filter(workspace=fresh, alerts=True).exclude(role="client"):
                        enqueue(who, "alert", f"news.{mid}.{ref}")
                return
            comparison = delta(m)
            if m.last_success and added and comparison and comparison["change"]:
                for recipient in Membership.objects.filter(workspace=fresh, alerts=True).exclude(role="client"):
                    enqueue(recipient, "alert", str(mid)+"."+str(comparison["after"].day))
        settle(r, "monitor", commit)
        return "ok" if rows else "empty"
    except (ValueError, PermissionDenied, Membership.DoesNotExist, Workspace.DoesNotExist) as err:
        if r:
            release(r)
        with transaction.atomic():
            current = binding.select_for_update().first()
            if not current:
                return "withdrawn"
            pause = max(300 * 2**min(8, m.failures), getattr(err, "retry_after", 0))
            Scan.objects.create(workspace_id=m.workspace_id, monitor=m, outcome="failed")
            binding.update(failures=m.failures+1, due=now()+timedelta(seconds=min(pause, 31536000)),
                           lease=None, lease_end=None)
        return "failed"


def enqueue(person, kind, slot):
    return Delivery.objects.get_or_create(recipient=person, workspace=person.workspace,
        kind=kind, slot=slot, defaults={"generation": person.generation, "language": person.language})[0]


def schedule(person, stamp):
    ws = person.workspace
    if not available(ws) or person.role == "client" or not verified(person.user):
        return
    today = stamp.date()
    if person.digest == "daily" or person.digest == "weekly" and today.weekday() == 0:
        enqueue(person, person.digest, today.isoformat())
    if person.user_id == ws.owner_id and ws.state == "trial" and ws.until-stamp <= timedelta(days=1):
        enqueue(person, "trial", str(ws.until.date()))


def letter(person, kind):
    ar = person.language == "ar"
    title = {
        "daily": ("Daily briefing", "موجز اليوم"), "weekly": ("Weekly report", "التقرير الأسبوعي"),
        "alert": ("Attention changed", "تغير الاهتمام"), "welcome": ("Welcome", "أهلاً بك"),
        "trial": ("Trial ends soon", "تنتهي التجربة قريباً"),
        "subscription": ("Subscription updated", "تم تحديث الاشتراك"),
        "payment": ("Payment status changed", "تغيرت حالة الدفع"),
    }[kind][ar]
    ws = Workspace.objects.get(pk=person.workspace_id)
    lines = [ws.name, ws.state, str(ws.until.date())]
    if kind in ("daily", "weekly", "alert"):
        lines.append("مقارنات موثقة" if ar else "Evidence comparisons")
        from .comparison import compare
        for card in compare(ws, person.language):
            lines += [card["title"], card["before"], card["after"], card["reason"],
                      card["idea"], " · ".join(card["evidence"]), card["source"]]
        for m in Monitor.objects.filter(workspace=ws, provider="wikimedia"):
            c = delta(m)
            if c:
                a, b = c["before"], c["after"]
                lines += [m.target, f"{a.day} · {a.value} · {a.ref}", f"{b.day} · {b.value} · {b.ref}",
                          f'{c["change"]:+d} · {b.url}', str(c["fetched"])]
            else:
                lines.append(m.target + (" · بيانات غير كافية" if ar else " · insufficient fresh data"))
        lines.append(settings.PUBLIC_ORIGIN + "/unsubscribe/" + str(person.unsubscribe) + "/")
    lines.append(settings.PUBLIC_ORIGIN + "/app/" + str(ws.pk) + "/")
    return title, "\n".join(lines)


def publication(person, slot):
    parts = slot.split(".")
    if len(parts) != 3 or not parts[1].isdigit() or not enabled():
        return None
    ws = person.workspace
    record = tracking.Signal.objects.select_related("monitor").filter(
        monitor_id=parts[1], monitor__workspace=ws, monitor__provider="news",
        monitor__paused=False, monitor__approver__workspace=ws, expires__gt=now(),
        ref=parts[2],
    ).first()
    if not record or not channels.current(record.monitor):
        return None
    try:
        member(record.monitor.approver.user, ws.pk, "monitor")
    except (PermissionDenied, Limit):
        return None
    data = record.data
    latest = record.monitor.signal_set.filter(data__id=data["id"]).order_by("-acquired", "-pk").first()
    if latest != record:
        return None
    title = "منشور جديد" if person.language == "ar" else "New publication"
    lines = [ws.name, data["account"], data["title"], data["author"], data["published_at"],
             data["url"], data["license"], record.ref,
             settings.PUBLIC_ORIGIN + "/unsubscribe/" + str(person.unsubscribe) + "/"]
    return title, "\n".join(lines)


def deliver(pk):
    d = Delivery.objects.filter(pk=pk, state="pending").first()
    if not d:
        return
    with transaction.atomic():
        ws = Workspace.objects.select_for_update().filter(pk=d.workspace_id).first()
        if not ws:
            return
        d = Delivery.objects.select_for_update().filter(pk=pk, state="pending").first()
        if not d:
            return
        p = d.recipient
        report = d.kind in ("daily", "weekly", "alert")
        if (p.workspace_id != ws.pk or not verified(p.user) or report and d.generation != p.generation or
            ws.state == "suspended" or report and (not available(ws) or p.role == "client") or
            d.kind == "alert" and not p.alerts or
            d.kind in ("daily", "weekly") and d.kind != p.digest or
            d.kind == "trial" and (ws.state != "trial" or not available(ws))):
            Delivery.objects.filter(pk=pk).update(state="suppressed")
            return
        story = d.kind == "alert" and d.slot.startswith("news.")
        message = publication(p, d.slot) if story else None
        legacy = d.kind == "alert" and not story and d.slot.partition(".")[2].isdigit()
        if (story and not message) or legacy:
            Delivery.objects.filter(pk=pk).update(state="suppressed")
            return
        if report:
            try:
                _, _, r = reserve(p.user, ws.pk, "view", "digest", d.kind,
                                  "delivery."+str(pk), "worker", ["reports"])
            except Limit:
                Delivery.objects.filter(pk=pk).update(state="quota")
                return
            if not r:
                return
            settle(r, "view", lambda _: None)
        title, body = message or letter(p, d.kind)
        d.state = "sending"
        d.save(update_fields=["state"])
        def transmit():
            active = Delivery.objects.filter(pk=pk, state="sending",
                recipient__user__is_active=True, recipient__user__email=p.user.email)
            if report:
                active = active.filter(recipient__generation=d.generation)
                current = Workspace.objects.filter(pk=ws.pk).first()
                if (not active.exists() or not current or not available(current) or
                        over_capacity(current) or not verified(p.user) or
                        (publication(p, d.slot) if story else letter(p, d.kind)) != (title, body)):
                    Delivery.objects.filter(pk=pk, state="sending").update(state="suppressed")
                    if story:
                        Receipt.objects.filter(pk=r.pk, lease=r.lease, operation="digest").delete()
                    return
            if not active.exists():
                return
            try:
                with override(p.language):
                    ok = send_mail(title, body, None, [p.user.email])
            except Exception:
                ok = False
            Delivery.objects.filter(pk=pk).update(state="sent" if ok else "uncertain",
                                                   sent=now() if ok else None)
            if ok and report and not story:
                from .slack import dispatch
                dispatch(pk)
        transaction.on_commit(transmit)


def tick(batch=50):
    stamp = now()
    tracking.purge()
    for model in (Observation, Snapshot):
        model.objects.filter(expires__lte=stamp).delete()
    Invitation.objects.filter(expires__lte=stamp).delete()
    Scan.objects.filter(acquired__lt=stamp-timedelta(days=30)).delete()
    Receipt.objects.filter(settled=False, reserved__lt=stamp-timedelta(minutes=5)).delete()
    Delivery.objects.filter(state="sending", created__lt=stamp-timedelta(hours=1)).update(state="uncertain")
    for mid in Monitor.objects.filter(paused=False, due__lte=stamp).filter(
            Q(lease_end__isnull=True) | Q(lease_end__lte=stamp)).order_by("due", "pk").values_list("pk", flat=True)[:batch]:
        scan(mid)
    for p in Membership.objects.select_related("workspace", "user").iterator():
        schedule(p, stamp)
    for pk in list(Delivery.objects.filter(state="pending").values_list("pk", flat=True)[:batch]):
        deliver(pk)
