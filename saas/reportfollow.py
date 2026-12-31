"""Double opt-in for one public report. Only the isolated mail catcher may receive mail."""
from datetime import datetime, timedelta
from uuid import uuid4
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.utils.crypto import salted_hmac
from django.utils.timezone import now
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from . import showcase
from .models import ReportFollow
from .services import authorize, verified

ROOT = "/demo/medscale/"


def private_mail():
    if settings.TEST:
        return settings.EMAIL_BACKEND == "django.core.mail.backends.locmem.EmailBackend"
    return (settings.EMAIL_BACKEND == "django.core.mail.backends.smtp.EmailBackend"
            and settings.EMAIL_HOST == "mailpit" and settings.EMAIL_PORT == 1025
            and not settings.EMAIL_HOST_USER and not settings.EMAIL_HOST_PASSWORD)


def address(user):
    return salted_hmac("medscale.optin", user.email.casefold(), algorithm="sha256").hexdigest()


def issue():
    return datetime.fromisoformat(showcase.edition()["as_of"])


def state(user, row):
    if row and not row.revoked and row.expires > now() and row.address == address(user):
        return "active" if row.confirmed else "pending"
    return "off"


@never_cache
@require_GET
def report(request, topic="product"):
    context = showcase.reading(request.LANGUAGE_CODE, None if topic == "full" else topic)
    user = request.user
    row = ReportFollow.objects.filter(user=user).first() if user.is_authenticated else None
    context.update(follow=state(user, row), mail_ready=private_mail(),
                   eligible=user.is_authenticated and verified(user),
                   can_revoke=bool(row and not row.revoked and row.expires > now()))
    return render(request, "saas/showcase.html", context)


def deliver(user, row, confirm=False):
    if not private_mail() or not verified(user) or row.address != address(user):
        return False
    ar = row.language == "ar"
    if confirm:
        title = "تأكيد متابعة تقرير ميدسكيل" if ar else "Confirm MedScale report updates"
        body = ("أكّد الطلب خلال ٢٤ ساعة. تجاهل الرسالة إذا لم تطلب التحديثات." if ar else
                "Confirm within 24 hours. If you did not request updates, ignore this message.")
        link = ROOT + "confirm/" + str(row.nonce) + "/"
    else:
        title = "إصدار جديد من تقرير ميدسكيل" if ar else "New MedScale report edition"
        body = showcase.edition()["as_of"]
        link = ROOT
    stop = "إلغاء المتابعة" if ar else "Unsubscribe"
    origin = settings.PUBLIC_ORIGIN
    text = f"{body}\n{origin}{link}?lang={row.language}\n\n{stop}\n{origin}{ROOT}?lang={row.language}#updates"
    try:
        return send_mail(title, text, None, [user.email]) == 1
    except Exception:
        return False


def locked(user):
    owner = User.objects.select_for_update().get(pk=user.pk)
    return owner, ReportFollow.objects.select_for_update().filter(user=owner).first()


@login_required
@require_POST
@transaction.atomic
def preference(request):
    user, row = locked(request.user)
    back = ROOT + "?lang=" + request.LANGUAGE_CODE + "#updates"
    if request.POST.get("action") == "stop":
        if row and not row.revoked:
            row.revoked, row.nonce = now(), uuid4()
            row.save(update_fields=["revoked", "nonce"])
        return redirect(back)
    authorize(request.POST.get("action") == "follow" and request.POST.get("agree") == "yes"
              and private_mail() and verified(user))
    if state(user, row) != "off":
        return redirect(back)
    at = now()
    row, _ = ReportFollow.objects.update_or_create(user=user, defaults=dict(
        language=request.LANGUAGE_CODE, address=address(user), nonce=uuid4(), requested=at,
        expires=at + timedelta(hours=24), confirmed=None, revoked=None, notified_through=None,
    ))
    if not deliver(user, row, confirm=True):
        row.revoked = now()
        row.save(update_fields=["revoked"])
        return HttpResponse("تعذر إرسال التأكيد" if row.language == "ar" else "Confirmation unavailable", status=503)
    return redirect(back)


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def confirm(request, nonce):
    user, row = locked(request.user)
    if (not private_mail() or not verified(user) or state(user, row) != "pending"
            or row.nonce != nonce):
        raise Http404
    if request.method == "GET":
        return render(request, "saas/confirm_report.html")
    authorize(request.POST.get("confirm") == "yes")
    row.confirmed = now()
    row.expires = row.confirmed + timedelta(days=365)
    row.notified_through = issue()
    row.nonce = uuid4()
    row.save()
    return redirect(ROOT + "?lang=" + row.language + "#updates")


@transaction.atomic
def notify(user_id):
    # Recheck consent and verification under the same lock as unsubscribe.
    user = User.objects.select_for_update().filter(pk=user_id).first()
    if user is None:
        return False
    row = ReportFollow.objects.select_for_update().filter(user=user).first()
    if state(user, row) != "active" or not row.notified_through or row.notified_through >= issue():
        return False
    if not deliver(user, row):
        return False
    row.notified_through = issue()
    row.save(update_fields=["notified_through"])
    return True
