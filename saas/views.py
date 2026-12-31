"""Customer HTML and same-origin JSON endpoints. All inputs are untrusted."""
import json
import uuid
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import transaction
from django.http import JsonResponse, HttpResponseBadRequest
from django.shortcuts import render, redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.timezone import now
from django.views.decorators.http import require_POST, require_http_methods
from allauth.account.decorators import reauthentication_required

import ledger
from . import services as svc, jobs, rights, comparison
from .models import (Workspace, Membership, Inquiry, Invitation, Monitor, Delivery,
                     Receipt, Observation, Invoice)


def say(request, en, ar):
    return ar if request.LANGUAGE_CODE == "ar" else en


def language(request, code):
    dest = request.GET.get("next", "/")
    if not dest.startswith("/") or not url_has_allowed_host_and_scheme(dest, allowed_hosts=set()):
        dest = "/"
    response = redirect(dest)
    response.set_cookie("flow_language", "ar" if code == "ar" else "en", max_age=31536000,
                        secure=request.is_secure(), samesite="Lax")
    return response


@require_POST
def preferences(request):
    response = redirect("/cookies/")
    value = "yes" if request.POST.get("optional") == "yes" else "no"
    response.set_cookie("flow_optional", value, max_age=15552000, samesite="Lax",
                        secure=request.is_secure(), httponly=True)
    messages.success(request, say(request, "Preferences saved.", "حُفظت التفضيلات."))
    return response


@require_POST
def inquiry(request):
    data = request.POST
    email = data.get("email", "").strip()
    text = data.get("message", "").strip()
    kind, domain = data.get("kind"), data.get("domain", "")
    try:
        validate_email(email)
        if not 1 <= len(text) <= 1000 or len(domain) > 253 or kind not in ("contact", "enterprise"):
            raise ValueError
    except (ValueError, ValidationError):
        return HttpResponseBadRequest()
    Inquiry.objects.create(kind=kind, domain=domain, email=email, message=text)
    messages.success(request, say(request, "Request recorded.", "سجلنا طلبك."))
    return redirect("/"+kind+"/")


def download(payload):
    response = JsonResponse(payload, json_dumps_params={"ensure_ascii": False})
    response["Content-Disposition"] = 'attachment; filename="flowstack.json"'
    return response


def failure(request, exc):
    if isinstance(exc, svc.Limit):
        msg = say(request, "This allowance has ended. Check usage and billing.",
                  "انتهى الحد المتاح. راجع الاستخدام والفوترة.")
    elif str(exc) == "Invalid company domain":
        msg = say(request, "Enter a company domain such as example.com, without a link or path.",
                  "أدخل نطاق الشركة مثل example.com دون رابط أو مسار.")
    elif str(exc) == "ownership":
        msg = say(request, "Transfer or delete owned workspaces first.", "انقل ملكية مساحاتك أو احذفها أولاً.")
    elif str(exc) in ("cancel_first", "missing_journal"):
        msg = say(request, "Deletion needs a settled subscription and available erasure log.",
                  "يتطلب الحذف تسوية الاشتراك وتوفر سجل الحذف.")
    elif str(exc) == "source_disabled":
        msg = say(request, "The provider is disabled.", "المصدر غير مفعل.")
    else:
        msg = say(request, "Request could not be completed. Check the fields and source availability.",
                  "تعذر إتمام الطلب. راجع الحقول وتوفر المصدر.")
    messages.error(request, msg)


@require_http_methods(["GET", "POST"])
def home(request):
    if "domain" in request.GET:
        value = request.GET["domain"].strip()
        if len(value) > 253:
            request.session.pop("business", None)
            failure(request, ValueError("Invalid company domain"))
        else:
            request.session["business"] = value
    if not request.user.is_authenticated:
        return redirect("/accounts/signup/?next=/app/")
    user, data = request.user, request.POST
    svc.authorize(svc.verified(user))
    if request.method == "POST":
        try:
            if data.get("task") == "profile":
                user.first_name = data["name"].strip()[:100]
                user.save(update_fields=["first_name"])
            elif data.get("task") == "accept":
                ws = svc.accept(user, uuid.UUID(data["token"]))
                return redirect(f"/app/{ws.pk}/")
            elif data.get("task") == "personal":
                return download(rights.personal(user))
            elif data.get("task") == "start":
                with transaction.atomic():
                    ws = svc.start(user, data["name"], data["domain"].strip(), data["kind"],
                                   uuid.UUID(data["parent"]) if data.get("parent") else None)
                    person = Membership.objects.get(user=user, workspace=ws)
                    person.language = request.LANGUAGE_CODE
                    person.save(update_fields=["language"])
                    jobs.enqueue(person, "welcome", "first")
                request.session.pop("business", None)
                return redirect(f"/app/{ws.pk}/")
            else:
                raise ValueError
        except (KeyError, ValueError, ValidationError) as exc:
            failure(request, exc)
        return redirect("/app/")
    return render(request, "saas/account.html", dict(
        ar=request.LANGUAGE_CODE == "ar", domain=request.session.get("business", ""),
        spaces=Membership.objects.filter(user=user).select_related("workspace"),
        invitations=Invitation.objects.filter(email__iexact=user.email, expires__gt=now()),
        owners=Workspace.objects.filter(owner=user), trial=not hasattr(user, "trial")))


@login_required
@require_POST
@reauthentication_required
def destructive(request, wid=None):
    try:
        if wid:
            ws = svc.member(request.user, wid, "erase")
            svc.authorize(request.POST.get("confirm") == ws.name)
            rights.erase(request.user, wid)
        else:
            svc.authorize(request.POST.get("confirm") == request.user.email)
            rights.delete_account(request.user)
            logout(request)
            return redirect("/")
    except (ValueError, OSError) as exc:
        failure(request, exc)
    return redirect("/app/")


@login_required
@require_POST
def api(request, wid):
    if request.content_type != "application/json":
        return JsonResponse({"error": "json_required"}, status=415)
    try:
        obj = ledger.decode(request.body)
        if not isinstance(obj, dict) or not isinstance(obj.get("name"), str):
            raise ValueError
        result = svc.execute(request.user, wid, obj["name"], obj.get("arguments", {}),
                             request.headers.get("Idempotency-Key"), surface="api")
        return JsonResponse(result)
    except PermissionDenied:
        return JsonResponse({"error": "access_denied"}, status=403)
    except svc.Limit:
        return JsonResponse({"error": "quota_or_term"}, status=429)
    except (ValueError, KeyError, TypeError, OverflowError, RecursionError):
        return JsonResponse({"error": "invalid_operation_or_key"}, status=400)


@transaction.atomic
def adjust(user, wid, data, lang):
    ws = svc.member(user, wid, "preferences", True)
    p = Membership.objects.get(user=user, workspace=ws)
    before = (p.digest, p.alerts, p.language)
    p.digest = data["digest"]
    if p.digest not in ("off", "weekly", "daily"):
        raise ValueError
    p.alerts = data.get("alerts") == "yes"
    if before != (p.digest, p.alerts, lang):
        p.generation = uuid.uuid4()
    p.language = lang
    p.save()
    svc.audit(ws, user, "delivery:preferences")


@require_http_methods(["GET", "POST"])
def unsubscribe(request, token):
    if request.method == "POST":
        Membership.objects.filter(unsubscribe=token).update(alerts=False, digest="off",
            generation=uuid.uuid4(), unsubscribe=uuid.uuid4())
        return redirect("/")
    return render(request, "saas/unsubscribe.html", {"ar": request.LANGUAGE_CODE == "ar"})


def command(request, wid, ctx):
    data, user = request.POST, request.user
    task = data["task"]
    if task == "invite":
        svc.invite(user, wid, data["email"], data["role"])
        send_mail("Flowstack", say(request, "An invitation is waiting at ", "لديك دعوة في ")
                  + settings.PUBLIC_ORIGIN + "/app/", None, [data["email"]])
    elif task == "revoke":
        with transaction.atomic():
            ws = svc.member(user, wid, "invite", True)
            Invitation.objects.filter(workspace=ws, pk=uuid.UUID(data["token"])).delete()
            svc.audit(ws, user, "invitation:revoked")
    elif task == "member":
        svc.change(user, wid, int(data["target"]), data["role"])
        return redirect("/app/")
    elif task == "preferences":
        adjust(user, wid, data, request.LANGUAGE_CODE)
    elif task == "peers":
        svc.authorize(data.get("consent") == "yes")
        ctx["peers"] = jobs.peers(user, wid, data["key"])
        ctx["searched"] = True
    elif task == "follow":
        svc.authorize(data.get("consent") == "yes")
        jobs.follow(user, wid, data["target"], int(data["interval"]))
    elif task == "stop":
        jobs.stop(user, wid, int(data["mid"]))
    elif task == "ingest":
        svc.authorize(data.get("rights") == "yes")
        events = ledger.decode(data["events"].encode())
        svc.ingest(user, wid, events, int(data["days"]))
    elif task == "report":
        return download(svc.execute(user, wid, "export_comparisons",
                        {"language": request.LANGUAGE_CODE}, data["key"], "web"))
    elif task == "analysis":
        args = ledger.decode(data.get("arguments", "{}").encode())
        if data["name"] == "sprint" and data.get("product"):
            args = {"product": data["product"], "language": request.LANGUAGE_CODE}
        ctx["result"] = svc.execute(user, wid, data["name"], args, data["key"], "web")
        ctx["raw"] = json.dumps(ctx["result"], ensure_ascii=False, indent=2)
    elif task == "approval":
        with transaction.atomic():
            ws = svc.member(user, wid, "research", True)
            svc.authorize(ws.owner_id == user.pk)
            if data.get("clear"):
                ws.brand_data.pop("approved", None)
            else:
                cards = comparison.compare(ws, request.LANGUAGE_CODE)
                approved = [card["evidence"] for card in cards if card["evidence"]]
                ws.brand_data["approved"] = approved
            ws.save(update_fields=["brand_data"])
            svc.audit(ws, user, "client:approval")
    elif task == "propose":
        ws = svc.member(user, wid, "research")
        svc.authorize(user.pk == ws.owner_id)
        return download(comparison.propose(ws, data["ref"], data["brand"], data["account"],
                                           data["when"]+":00Z", request.LANGUAGE_CODE))
    elif task == "portable":
        return download(rights.portable(user, wid))
    else:
        raise ValueError
    if not ctx:
        messages.success(request, say(request, "Saved.", "تم الحفظ."))
        return redirect(request.path)


@login_required
@require_http_methods(["GET", "POST"])
def workspace(request, wid):
    user, ctx = request.user, {}
    if request.method == "POST":
        try:
            response = command(request, wid, ctx)
            if response is not None:
                return response
        except (ValueError, KeyError, TypeError, ValidationError, OverflowError, RecursionError) as exc:
            failure(request, exc)
            return redirect(request.path)
    ws = svc.member(user, wid, "preferences")
    p = Membership.objects.get(workspace=ws, user=user)
    caps = svc.limits(ws)
    spent = svc.usage(ws, now())
    capacity = svc.over_capacity(ws)
    owner = user.pk == ws.owner_id
    active = svc.available(ws) and (owner or not capacity)
    review = svc.reviewable(ws) and (owner or not capacity)
    perms = svc.ROLES[p.role].split()
    if capacity:
        perms = ["view", "monitor", "invite"] if owner else []
    ctx.update(review=review, capacity=capacity)
    ctx.update(ar=request.LANGUAGE_CODE == "ar", w=ws, p=p, active=active,
        owner=user.pk == ws.owner_id, perms=perms, enabled=jobs.enabled(), caps=caps,
        usage=[(k, spent[k], caps[k]) for k in ("lookups", "research", "api", "mcp", "reports", "exports", "images")],
        key=uuid.uuid4().hex, roles=list(svc.ROLES)[1:],
        deliveries=Delivery.objects.filter(recipient=p).order_by("-created")[:10])
    if user.pk == ws.owner_id:
        from .billing import offerings
        account = getattr(ws, "billing", None)
        if ws.plan != "enterprise" and ws.state in ("trial", "expired", "canceled", "active"):
            ctx["offers"] = [choice for choice in offerings()
                             if not account or choice[0] == account.provider]
        ctx["invoices"] = list(Invoice.objects.filter(workspace=ws).prefetch_related(
            "refunds").order_by("-occurred_at")[:25])
        for doc in ctx["invoices"]:
            doc.request_key = uuid.uuid4()
    if active and "invite" in perms:
        ctx.update(team=Membership.objects.filter(workspace=ws).select_related("user"),
                   invites=Invitation.objects.filter(workspace=ws, expires__gt=now()))
    if active and p.role == "client":
        approved = ws.brand_data.get("approved", [])
        ctx["client_cards"] = [c for c in comparison.compare(ws, request.LANGUAGE_CODE)
                               if c["evidence"] and c["evidence"] in approved]
    if active and "research" in perms:
        ctx["tools"] = svc.allowed_tools(user, wid, write=True)
    if review and "view" in perms:
        ctx["comparisons"] = comparison.compare(ws, request.LANGUAGE_CODE)
        ctx.update(observations=Observation.objects.filter(workspace=ws, expires__gt=now())
                    .order_by("-observed")[:25],
                   monitors=[(m, jobs.delta(m), m.scan_set.order_by("-id").first())
                             for m in Monitor.objects.filter(workspace=ws)])
    return render(request, "saas/workspace.html", ctx)
