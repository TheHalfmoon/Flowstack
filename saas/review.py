"""Internal review calendar. No provider calls, publishing grants or dispatch."""
import re
import uuid
from datetime import datetime, timezone

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import now
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from . import services
from .models import DraftReview, Membership, PublishingPreference


def preferences(data):
    account = data["account"].strip()
    if (not re.fullmatch(r"@?[\w][\w.-]{0,78}", account) or
            data["audience"] not in ("private", "friends", "public") or
            data["disclosure"] not in ("none", "own", "paid", "both") or
            data["synthetic"] not in ("yes", "no")):
        raise ValueError
    return dict(account=account, audience=data["audience"], disclosure=data["disclosure"],
                synthetic=data["synthetic"] == "yes")


@transaction.atomic
def change(ws, user, policy, manage, data):
    action = data["action"]
    revision = policy.revision if policy else 0
    if data["revision"] != str(revision):
        raise ValueError
    slots = DraftReview.objects.filter(workspace=ws)
    if action == "settings":
        services.authorize(manage)
        values = preferences(data)
        if policy and all(getattr(policy, k) == v for k, v in values.items()):
            return
        PublishingPreference.objects.update_or_create(
            workspace=ws, defaults=dict(values, revision=revision + 1))
        slots.filter(approved_revision__isnull=False).update(approved_revision=None, approved_at=None)
    elif not policy:
        raise ValueError
    elif action == "schedule":
        caption = data["caption"].strip()
        due = datetime.strptime(data["due"], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
        if not caption or len(caption) > 2000 or due <= now() or "\x00" in caption:
            raise ValueError
        _, created = slots.get_or_create(workspace=ws, caption=caption, due=due, canceled_at=None)
        if not created:
            return
    elif action in ("approve", "cancel"):
        item = get_object_or_404(slots, id=uuid.UUID(data["item"]), canceled_at=None)
        if action == "approve":
            services.authorize(manage and data.get("confirm") == "yes")
            if item.approved_revision is not None:
                raise ValueError
            item.approved_revision = revision
            item.approved_at = now()
        else:
            item.canceled_at = now()
            item.approved_revision = item.approved_at = None
        item.save()
    else:
        raise ValueError
    services.audit(ws, user, "draft_review_" + action)


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def calendar(request, wid):
    user = request.user
    try:
        ws = services.member(user, wid, "write", True)
    except services.Limit:
        return redirect(f"/app/{wid}/")
    role = Membership.objects.get(workspace=ws, user=user).role
    manage = "monitor" in services.ROLES[role].split()
    policy = PublishingPreference.objects.filter(workspace=ws).first()
    if request.method == "POST":
        try:
            change(ws, user, policy, manage, request.POST)
        except (KeyError, ValueError):
            return render(request, "saas/review_error.html", {"w": ws}, status=400)
        return redirect(request.path)
    slots = DraftReview.objects.filter(workspace=ws).order_by("due", "id")
    return render(request, "saas/review.html", {
        "w": ws, "manage": manage, "policy": policy, "at": now(),
        "page": Paginator(slots, 12).get_page(request.GET.get("page")),
    })
