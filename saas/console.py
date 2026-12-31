"""Restricted service operations. Never assume another user's identity."""
from datetime import timedelta
from decimal import Decimal
import re
from uuid import UUID

from django.contrib.auth.models import User
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Max, Q, Sum
from django.http import HttpResponseBadRequest, HttpResponseRedirect
from django.shortcuts import render
from django.utils.timezone import now
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods

from .commerce import Invoice, Refund
from .models import (Audit, Delivery, Inquiry, Monitor, Observation, Organization,
                     Receipt, Scan, Switch, Trial, Workspace)
from .operations_log import OperatorAction, ServiceCost
from .services import verified


FLAGS = ("pause_data", "pause_registration")
COSTS = ("provider", "ai", "infrastructure")
TABS = ("overview", "customers", "organizations", "subscriptions", "support", "history")


def authorize(user):
    if not (verified(user) and user.is_staff and user.has_perm("saas.operate")):
        raise PermissionDenied


def validate(condition):
    if not condition:
        raise ValueError


def number(value):
    validate(re.fullmatch("[1-9][0-9]{0,17}", value))
    return int(value)


@transaction.atomic
def update(actor, form):
    actor = User.objects.select_for_update().get(pk=actor.pk)
    authorize(actor)
    action, target = form.get("action", ""), form.get("target", "")
    reason = form.get("reason", "").strip()
    validate(5 <= len(reason) <= 240 and reason.isprintable())
    if action in ("suspend", "restore"):
        customer = User.objects.select_for_update().get(pk=number(target))
        if (customer.pk == actor.pk or customer.is_staff or customer.is_superuser
                or customer.user_permissions.exists() or customer.groups.exists()):
            raise PermissionDenied
        before, after = customer.is_active, action == "restore"
        validate(before != after)
        if after:
            previous = OperatorAction.objects.filter(
                target=target, action__in=("suspend", "restore")).order_by("-pk").first()
            validate(previous and previous.action == "suspend")
        customer.is_active = after
        customer.save(update_fields=["is_active"])
    elif action == "rename":
        org = Organization.objects.select_for_update().get(pk=UUID(target))
        target = str(org.pk)
        before, after = org.name, form.get("name", "").strip()
        validate(1 <= len(after) <= 100 and after.isprintable() and after != before)
        org.name = after
        org.save(update_fields=["name"])
    elif action in ("close", "reopen"):
        ticket = Inquiry.objects.select_for_update().get(pk=number(target))
        before, after = ticket.closed, action == "close"
        validate(before != after)
        ticket.closed = after
        ticket.save(update_fields=["closed"])
    elif action in ("pause", "resume"):
        validate(target in FLAGS)
        flag, _ = Switch.objects.select_for_update().get_or_create(name=target)
        before, after = flag.enabled, action == "pause"
        validate(before != after)
        flag.enabled = after
        flag.save(update_fields=["enabled"])
    elif action == "cost":
        month = now().date().replace(day=1)
        validate(target in COSTS and form.get("month") == month.isoformat())
        amount = form.get("usd", "")
        validate(re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?", amount))
        after = int(Decimal(amount) * 100)
        cost, new = ServiceCost.objects.select_for_update().get_or_create(
            category=target, month=month, defaults={"usd_minor": after})
        before = "" if new else cost.usd_minor
        validate(before != after)
        if not new:
            cost.usd_minor = after
            cost.save()
        target += "/" + month.isoformat()
    else:
        raise ValueError
    OperatorAction.objects.create(actor=actor, action=action, target=target,
                                  before=str(before), after=str(after), reason=reason)


def cohort(size, count):
    return {"size": size, "count": count, "pct": round(100 * count / size, 1) if size else None}


def overview(at):
    start = at.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    paid = Invoice.objects.filter(status="paid", occurred_at__lte=at, amount_minor__gt=0)
    opening = Workspace.objects.filter(pk__in=paid.filter(
        occurred_at__lte=at - timedelta(days=30)).values("workspace_id"))
    size = opening.count()
    retained = opening.filter(state__in=("active", "canceling"), until__gt=at).count()
    lost = opening.filter(state="canceled").count()
    creators = Audit.objects.filter(action="created", workspace_id__in=paid.values("workspace_id"))
    trials = Trial.objects.filter(started__lte=at)
    converted = trials.filter(user_id__in=creators.values("actor_id")).count()
    revenue = paid.filter(occurred_at__gte=start).values("currency").annotate(
        total=Sum("amount_minor"), documents=Count("pk")).order_by("currency")
    costs = {line.category: line for line in ServiceCost.objects.filter(month=start.date())}
    flags = dict(Switch.objects.filter(name__in=FLAGS).values_list("name", "enabled"))
    recent = at - timedelta(hours=24)
    queue = Monitor.objects.filter(due__lte=at)
    scans = Scan.objects.filter(acquired__gte=recent).values("outcome").annotate(
        count=Count("pk")).order_by("outcome")
    return {
        "month": start.date().isoformat(), "revenue": revenue,
        "converted": cohort(trials.count(), converted), "retained": cohort(size, retained),
        "lost": cohort(size, lost), "flags": [(key, flags.get(key, False)) for key in FLAGS],
        "costs": [(key, Decimal(costs[key].usd_minor) / 100 if key in costs else None,
                   costs[key].updated if key in costs else None) for key in COSTS],
        "open_tickets": Inquiry.objects.filter(closed=False).count(),
        "pending": Delivery.objects.filter(state="pending").count(),
        "failed_mail": Delivery.objects.filter(state="failed").count(),
        "due": queue.count(), "late": queue.filter(due__lt=at-timedelta(hours=1)).count(),
        "failed": Monitor.objects.filter(failures__gt=0).order_by("-failures", "pk")[:10],
        "scan_counts": scans, "stuck": Receipt.objects.filter(
            settled=False, reserved__lt=at-timedelta(minutes=5)).count(),
        "latest": Observation.objects.filter(expires__gt=at).aggregate(
            acquired=Max("acquired"), observed=Max("observed")),
        "usage": Receipt.objects.filter(settled=True, reserved__gte=start).values(
            "surface").annotate(calls=Count("pk"), spaces=Count("workspace_id", distinct=True)
                                ).order_by("surface"),
    }


def listing(tab, at, term):
    if tab == "customers":
        items = User.objects.filter(is_staff=False, is_superuser=False)
        if term:
            items = items.filter(username__icontains=term)
        return items.annotate(spaces=Count("workspace")).order_by("-pk")
    if tab == "organizations":
        return Organization.objects.filter(name__icontains=term).annotate(
            spaces=Count("workspace")).order_by("name", "pk")
    if tab == "subscriptions":
        month = at.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        return Workspace.objects.filter(name__icontains=term).select_related(
            "organization", "billing").annotate(
            calls=Count("receipt", filter=Q(receipt__settled=True, receipt__reserved__gte=month))
        ).order_by("-created", "pk")
    if tab == "support":
        return Inquiry.objects.order_by("closed", "-created", "-pk")
    return OperatorAction.objects.order_by("-pk")


@never_cache
@require_http_methods(["GET", "POST"])
@csrf_protect
def console(request):
    authorize(request.user)
    ar = getattr(request, "LANGUAGE_CODE", "en") == "ar"
    tab = request.GET.get("tab", "overview")
    if tab not in TABS:
        return HttpResponseBadRequest()
    if request.method == "POST":
        try:
            update(request.user, request.POST)
        except (ValueError, ObjectDoesNotExist):
            return HttpResponseBadRequest("طلب غير صالح أو قديم" if ar else "Invalid or outdated request")
        return HttpResponseRedirect("/operations/?tab=" + tab + "&lang=" + ("ar" if ar else "en"))
    at = now()
    context = {"ar": ar, "tab": tab, "as_of": at}
    if tab == "overview":
        context.update(overview(at))
        from .refunds import sandbox
        from .billing import Disabled
        try:
            sandbox()
            context["refund_mode"] = True
        except Disabled:
            context["refund_mode"] = False
        queue = Refund.objects.filter(status__in=Refund.RESERVED).select_related(
            "invoice__workspace").order_by("created")
        context["refunds"] = Paginator(queue, 15).get_page(request.GET.get("refunds"))
        context["refund_totals"] = Refund.objects.filter(status="succeeded", updated__gte=at.replace(
            day=1, hour=0, minute=0, second=0, microsecond=0)).values("invoice__currency").annotate(
                total=Sum("amount_minor")).order_by("invoice__currency")
    else:
        term = request.GET.get("q", "").strip()[:80]
        context["term"] = term
        context["page"] = Paginator(listing(tab, at, term), 20).get_page(request.GET.get("page"))
        if tab == "history":
            context["audit"] = Audit.objects.order_by("-time", "-pk")[:20]
    return render(request, "saas/console.html", context)
