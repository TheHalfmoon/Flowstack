"""One access and settlement path for hosted callers."""
import re
import uuid
from datetime import timedelta
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.core.validators import validate_email
from django.db import transaction
from django.utils.timezone import now
from allauth.account.models import EmailAddress

import engine
import ledger
from operations import ALIASES
from .models import (Organization, Workspace, Membership, Invitation, Trial,
                     Receipt, Observation, Audit, Monitor)

ROLES = {
    "owner": "view research write monitor invite transfer billing erase export preferences ingest",
    "administrator": "view research write monitor invite preferences ingest",
    "manager": "view research write monitor preferences ingest",
    "analyst": "view research preferences",
    "editor": "view research write preferences",
    "viewer": "view preferences",
    "client": "preferences",
}
# The provisional final allowance counts rendered SVGs per UTC month.
LIMITS = {
    "starter": (5, 250, 1, 100, 500, 250, 31, 5, 30, 1000, 5),
    "pro": (20, 1000, 3, 500, 3000, 1500, 124, 20, 90, 5000, 20),
    "scale": (60, 3000, 10, 1500, 12000, 5000, 372, 60, 180, 10000, 60),
}
METERS = "watches lookups seats research api mcp reports exports days storage images".split()
READ = set(("research post format hook compare audience companies creators briefing changes "
            "leaders patterns snapshot openers sprint get_evidence diagnose competitors ideas meta_ads "
            "profiles saved market index explore research_ads history timeline discover_competitors "
            "compare_competitors creator_fit analyze_comments detect_trends analyze_ad "
            "explain_recommendation breakdown get_campaign_results compare_campaigns "
            "fill_template decks create_postral_draft generate_creative_brief generate_content_calendar generate_campaign export_report").split())
WRITE = set("watch feedback memory outcome save_brand bookmark remove_bookmark record_test save_template save_deck".split())


class Limit(ValueError):
    pass


def limits(ws):
    caps = dict(zip(METERS, LIMITS.get(ws.plan, (0,) * len(METERS))))
    if ws.state == "trial" and ws.plan == "starter" and ws.until > now():
        caps["seats"] = 2
    return caps


def over_capacity(ws):
    caps = limits(ws)
    return (Membership.objects.filter(workspace=ws).count() > caps["seats"] or
            Monitor.objects.filter(workspace=ws).count() > caps["watches"])


def reviewable(ws):
    return available(ws) or (ws.state == "past_due" and ws.grace is not None and now() < ws.grace)


def verified(user):
    return (user.is_authenticated and user.is_active and
            EmailAddress.objects.filter(user=user, user__is_active=True, verified=True,
                                        email__iexact=user.email).exists())


def authorize(condition):
    if not condition:
        raise PermissionDenied


def available(ws):
    return ws.state in ("trial", "active", "canceling") and ws.until > now()


def member(user, workspace_id, action="view", lock=False):
    authorize(verified(user))
    qs = Workspace.objects.select_for_update() if lock else Workspace.objects
    ws = qs.filter(pk=workspace_id).first()
    authorize(ws and ws.state != "suspended")
    role = Membership.objects.filter(workspace=ws, user=user).values_list("role", flat=True).first()
    authorize(role in ROLES and action in ROLES[role].split())
    authorize((role == "owner") == (ws.owner_id == user.pk))
    if action not in ("billing", "erase", "export", "preferences"):
        if over_capacity(ws) and (user.pk != ws.owner_id or action not in ("view", "invite", "monitor")):
            raise Limit("capacity")
        if not (action == "view" and reviewable(ws)):
            if not available(ws):
                raise Limit("service_expired")
    return ws


def audit(workspace, user, action):
    Audit.objects.create(workspace=workspace, actor=user, action=action)


@transaction.atomic
def start(user, name, domain, kind="personal", parent=None):
    authorize(verified(user))
    user = User.objects.select_for_update().get(pk=user.pk)
    authorize(user.is_active)
    from .adapter import registration_open
    authorize(registration_open())
    from django.conf import settings
    from .providers import company_domain
    domain = company_domain(domain, fixture=settings.TEST)
    if not (name.strip() and len(name) <= 100 and
            kind in ("personal", "team", "agency", "client")):
        raise ValueError("invalid_workspace")
    if parent:
        organization = member(user, parent, "billing", True).organization
    else:
        organization = Organization.objects.create(name=name.strip())
    trial = Trial.objects.get_or_create(user=user)[1]
    ws = Workspace.objects.create(organization=organization, owner=user, name=name.strip(),
        domain=domain, kind=kind, state="trial" if trial else "expired",
        until=now() + timedelta(days=3 if trial else 0))
    Membership.objects.create(workspace=ws, user=user, role="owner")
    audit(ws, user, "created")
    return ws


def room(ws, accepting=False):
    seats = Membership.objects.filter(workspace=ws).count()
    if not accepting:
        seats += Invitation.objects.filter(workspace=ws, expires__gt=now()).count()
    if seats >= limits(ws)["seats"]:
        raise Limit("seats")


@transaction.atomic
def invite(user, wid, email, role):
    ws = member(user, wid, "invite", True)
    if over_capacity(ws):
        raise Limit("capacity")
    sender = Membership.objects.get(workspace=ws, user=user)
    authorize(role in ROLES and role != "owner" and
              (sender.role == "owner" or role != "administrator"))
    email = email.strip().lower()
    validate_email(email)
    authorize(not Membership.objects.filter(workspace=ws, user__email__iexact=email).exists())
    Invitation.objects.filter(workspace=ws, expires__lte=now()).delete()
    if Invitation.objects.filter(workspace=ws, email=email).exists():
        raise ValueError("pending")
    room(ws)
    audit(ws, user, "invited")
    return Invitation.objects.create(workspace=ws, sender=sender, email=email, role=role,
                                     expires=now() + timedelta(days=7))


@transaction.atomic
def accept(user, token):
    authorize(verified(user))
    q = Invitation.objects.filter(pk=token, email__iexact=user.email)
    wid = q.values_list("workspace_id", flat=True).first()
    authorize(wid)
    ws = Workspace.objects.select_for_update().get(pk=wid)
    invitation = q.filter(workspace=ws, expires__gt=now()).first()
    authorize(invitation and available(ws) and invitation.sender.workspace_id == wid)
    member(invitation.sender.user, wid, "invite")
    authorize(not Membership.objects.filter(workspace=ws, user=user).exists())
    room(ws, True)
    Membership.objects.create(workspace=ws, user=user, role=invitation.role)
    invitation.delete()
    audit(ws, user, "accepted")
    return ws


@transaction.atomic
def change(user, wid, target, role):
    ws = member(user, wid, "transfer" if role == "owner" else "invite", True)
    person = Membership.objects.filter(workspace=ws, pk=target).first()
    authorize(person and person.user_id != user.pk and person.role != "owner")
    authorize(role in ROLES or role == "remove")
    if ws.owner_id != user.pk:
        authorize("administrator" not in (person.role, role))
    if role == "owner":
        authorize(verified(person.user))
        old = Membership.objects.get(workspace=ws, user=user)
        old.role = "administrator"
        old.save(update_fields=["role"])
        ws.owner = person.user
        ws.save(update_fields=["owner"])
    Invitation.objects.filter(sender=person).delete()
    if role == "remove":
        person.delete()
    else:
        person.role = role
        person.generation = uuid.uuid4()
        person.save(update_fields=["role", "generation"])
        if "monitor" not in ROLES[role].split():
            Monitor.objects.filter(approver=person).delete()
    audit(ws, user, "member:" + role)


def usage(ws, at):
    window = at.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    tally = dict.fromkeys(METERS, 0)
    for ts, meters in Receipt.objects.filter(workspace=ws, reserved__gte=window).values_list("reserved", "meters"):
        for key in meters:
            if key != "research" or at.date() == ts.date():
                tally[key] += 1
    return tally


def reserve(user, wid, action, operation, payload, key, surface, meters, grant=None):
    if not isinstance(key, str) or not re.fullmatch(r"[!-~]{1,100}", key):
        raise ValueError("invalid_key")
    with transaction.atomic():
        ws = member(user, wid, action, True)
        if over_capacity(ws):
            raise Limit("capacity")
        actor = Membership.objects.get(workspace=ws, user=user)
        authorize(grant is None or grant())
        at = now()
        Receipt.objects.filter(workspace=ws, settled=False, reserved__lt=at-timedelta(minutes=5)).delete()
        fp = ledger.digest([actor.pk, operation, surface, payload])
        existing = Receipt.objects.filter(workspace=ws, key=key).first()
        if existing:
            if existing.fingerprint != fp or not existing.settled:
                raise ValueError("key_conflict")
            return ws, actor, None
        spent, caps = usage(ws, at), limits(ws)
        for meter in meters:
            if spent[meter] >= caps[meter]:
                raise Limit(meter)
        receipt = Receipt.objects.create(workspace=ws, actor=actor, operation=operation,
            surface=surface, key=key, meters=meters, fingerprint=fp)
        return ws, actor, receipt


def settle(receipt, action, save, grant=None):
    with transaction.atomic():
        user = receipt.actor.user
        ws = member(user, receipt.workspace_id, action, True)
        authorize(grant is None or grant())
        authorize(Receipt.objects.filter(pk=receipt.pk, lease=receipt.lease,
            actor__user=user, settled=False, reserved__gt=now()-timedelta(minutes=5)).exists())
        save(ws)
        receipt.settled = True
        receipt.save(update_fields=["settled"])
        audit(ws, user, receipt.surface + "/" + receipt.operation)


def release(receipt):
    Receipt.objects.filter(pk=receipt.pk, lease=receipt.lease, settled=False).delete()


COMPARISON = {
    "name": "monitor_changes",
    "description": "Dated workspace comparisons, sources, coverage gaps and test ideas",
    "inputSchema": {"type": "object", "properties": {
        "language": {"type": "string", "enum": ["en", "ar"]}}, "additionalProperties": False},
    "annotations": {"readOnlyHint": True, "openWorldHint": False},
}


def allowed_tools(user, workspace_id, write=False):
    ws = member(user, workspace_id, "research")
    role = Membership.objects.get(workspace=ws, user=user).role
    names = READ | (WRITE if write and "write" in ROLES[role].split() else set())
    return [COMPARISON, {**COMPARISON, "name": "export_comparisons",
        "description": "Export the current cited comparison set using the workspace export quota"}] + [t for t in engine.TOOLS if ALIASES.get(t["name"], t["name"]) in names]


def execute(user, workspace_id, name, args, key, surface="mcp", grant=None):
    if name in ("monitor_changes", "export_comparisons"):
        if not isinstance(args, dict) or set(args)-{"language"} or args.get("language", "en") not in ("en", "ar"):
            raise ValueError("language")
    else:
        engine.check(name, args)
    canonical = ALIASES.get(name, name)
    authorize(canonical in READ | WRITE or canonical in ("monitor_changes", "export_comparisons"))
    authorize(surface in ("web", "api", "mcp", "desktop"))
    if surface == "mcp":
        authorize(grant is not None)
    action = "write" if canonical in WRITE else "research"
    meters = ["research"] + ([] if surface == "web" else ["mcp" if surface == "mcp" else "api"])
    if canonical in ("export_comparisons", "export_report"):
        meters.append("exports")
    ws, actor, receipt = reserve(user, workspace_id, action, name, args, key, surface, meters, grant)
    if not receipt:
        return {"items": [], "as_of": "unknown", "evidence": [], "replayed": True}
    try:
        if canonical in ("monitor_changes", "export_comparisons"):
            from .comparison import compare
            lang = args.get("language", "en")
            cards = compare(ws, lang)
            def confirm(fresh):
                if cards != compare(fresh, lang):
                    raise ValueError("stale_evidence")
            settle(receipt, action, confirm, grant)
            return {"items": cards, "as_of": now().date().isoformat(),
                    "evidence": [ref for card in cards for ref in card["evidence"]]}
        evidence = list(Observation.objects.filter(workspace=ws, seq__lte=ws.revision,
            observed__lte=now(), expires__gt=now()).order_by("seq", "ref"))
        archive = {}
        rows = ledger.project([r.event for r in evidence], archive)
        doc = engine.validate(dict(rows=[], settings=actor.private))
        if canonical == "watch" and args.get("action") == "add":
            if (args.get("brand") not in doc["settings"]["watch"] and
                    len(doc["settings"]["watch"]) >= limits(ws)["watches"]):
                raise Limit("watches")
        view = engine.state(doc, ws.revision, str(ws.pk), rows)
        view["_archive"] = archive
        result = engine.operate(view, name, args)
        def commit(fresh):
            if ws.revision != fresh.revision or any(r.expires <= now() for r in evidence):
                raise ValueError("stale_evidence")
            if engine.mutates(name, args):
                actor.private = engine.validate(doc)["settings"]
                actor.save(update_fields=["private"])
                fresh.revision += 1
                fresh.save(update_fields=["revision"])
        settle(receipt, action, commit, grant)
        return result
    except Exception:
        release(receipt)
        raise


@transaction.atomic
def ingest(user, wid, rows, valid_days):
    """Explicitly authorized events only. Never infer a license from a URL."""
    from datetime import datetime
    ws = member(user, wid, "ingest", True)
    caps = limits(ws)
    if not (isinstance(rows, list) and 1 <= len(rows) <= 250 and
            type(valid_days) is int and 1 <= valid_days <= caps["days"]):
        raise ValueError("invalid_import")
    history = Observation.objects.filter(workspace=ws)
    from .models import Signal
    prior = history.count() + ws.snapshot_set.count() + Signal.objects.filter(monitor__workspace=ws).count()
    expires = now() + timedelta(days=valid_days)
    added = 0
    for raw in rows:
        event = ledger.normalize(raw)
        stamp = datetime.fromisoformat(event["observed_at"])
        if stamp > now():
            raise ValueError("future_event")
        item, ref = ledger.item_key(event), ledger.reference(event)
        facts = ledger.digest([event.get(k) for k in ("kind", "brand", "published_at", "url", "brand_id")])
        if history.filter(item=item).exclude(facts=facts).exists():
            raise ValueError("conflicting_facts")
        existing = history.filter(ref=ref).first()
        if existing:
            if existing.event != event:
                raise ValueError("conflicting_event")
            continue
        if prior + added >= caps["storage"]:
            raise Limit("storage")
        Observation.objects.create(workspace=ws, ref=ref, item=item, facts=facts, observed=stamp,
                                   expires=expires, seq=ws.revision+1, event=event)
        added += 1
    if added:
        ws.revision += 1
        ws.save(update_fields=["revision"])
        audit(ws, user, "import")
    return added
