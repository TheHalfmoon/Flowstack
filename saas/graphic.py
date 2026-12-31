"""Owner-confirmed, first-party evidence. No external resources or active SVG content."""
from collections import Counter
from xml.etree import ElementTree as ET

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponse
from django.utils.timezone import now
from django.views.decorators.http import require_POST

import ledger
from . import services
from .models import Observation

KINDS = (
    ("video", "Video", "فيديو"),
    ("image", "Image", "صورة"),
    ("carousel", "Carousel", "صور متتابعة"),
    ("text", "Text", "نص"),
    ("ad", "Ad", "إعلان"),
)


def evidence(ws):
    """One latest valid observation per item. Never combine provider feeds with uploads."""
    at = now()
    history = Observation.objects.filter(
        workspace=ws, observed__lte=at, expires__gt=at, seq__lte=ws.revision,
        event__platform__in=["owned", "source"],
    ).order_by("item", "-observed").values_list("item", "ref", "event__kind", "observed")
    latest = {}
    for item, ref, kind, observed in history.iterator():
        latest.setdefault(item, (ref, kind, observed.date().isoformat()))
    if not latest:
        raise ValueError("no_evidence")
    return sorted(latest.values())


def render_svg(rows):
    """Only include controlled vocabulary, aggregate counts, dates and an evidence digest."""
    counts = Counter(kind for _, kind, _ in rows)
    dates = [day for _, _, day in rows]
    total = len(rows)
    svg = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", width="1200", height="800",
                     viewBox="0 0 1200 800", role="img")
    ET.SubElement(svg, "title").text = "Flowstack · Content mix / توزيع المحتوى"
    ET.SubElement(svg, "desc").text = " · ".join(
        f"{en} / {ar} {counts[key]}" for key, en, ar in KINDS)
    ET.SubElement(svg, "metadata").text = "Evidence SHA-256 " + ledger.digest(rows)
    ink, paper, lime = "#112f2b", "#f7f9f4", "#bcf599"

    def block(x, y, w, h, color, radius=0):
        ET.SubElement(svg, "rect", x=str(x), y=str(y), width=str(w), height=str(h),
                      fill=color, rx=str(radius))

    def text(x, y, value, size, color=ink, bold=False, rtl=False):
        ET.SubElement(svg, "text", x=str(x), y=str(y), fill=color, direction="rtl" if rtl else "ltr",
                      **{"font-family": "Arial, sans-serif", "font-size": str(size),
                         "font-weight": "700" if bold else "400"}).text = value

    block(0, 0, 1200, 800, paper)
    block(0, 0, 1200, 202, ink)
    for i in range(3):
        block(64 + 10*i, 38 + 10*i, 30, 7, lime, 3)
    text(134, 62, "Flowstack", 32, paper, True)
    text(64, 146, "Content mix", 60, lime, True)
    text(1136, 146, "توزيع المحتوى", 56, lime, True, True)
    text(64, 259, "Distinct items", 26, bold=True)
    text(1136, 259, "عناصر فريدة", 26, bold=True, rtl=True)
    text(554, 260, str(total), 34, bold=True)
    for i, (key, en, ar) in enumerate(KINDS):
        y = 307 + 67*i
        count = counts[key]
        text(64, y+20, en, 25)
        block(235, y, 565, 20, "#d9e8df", 8)
        if count:
            block(235, y, round(565*count/total, 2), 20, "#167357", 8)
        text(833, y+20, str(count), 25, bold=True)
        text(1136, y+20, ar, 25, rtl=True)
    block(64, 647, 1072, 2, "#cbd8ce")
    text(64, 700, "Observation dates", 23)
    text(410, 700, f"{min(dates)}  –  {max(dates)}  UTC", 23, bold=True)
    text(1136, 700, "تواريخ الرصد", 23, rtl=True)
    text(64, 752, "Uploaded evidence · Latest capture per item", 21)
    text(1136, 752, "أدلة مرفوعة · أحدث رصد لكل عنصر", 21, rtl=True)
    return ET.tostring(svg, encoding="utf-8", xml_declaration=True)


def generate(user, wid, key):
    ws = services.member(user, wid, "research")
    services.authorize(user.pk == ws.owner_id)
    rows = evidence(ws)
    payload = {"chart": "content-mix-v1", "inputs": ledger.digest(rows)}
    _, _, receipt = services.reserve(user, wid, "research", "evidence_svg", payload,
                                     key, "web", ["images"])

    def confirm(fresh):
        services.authorize(user.pk == fresh.owner_id)
        if evidence(fresh) != rows:
            raise ValueError("stale_evidence")

    try:
        response = HttpResponse(render_svg(rows), content_type="image/svg+xml; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="flowstack-content-mix.svg"'
        response["Content-Security-Policy"] = "default-src 'none'; sandbox"
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        if receipt:
            services.settle(receipt, "research", confirm)
        else:
            # Rebuild identical bytes only while the evidence and access remain valid.
            with transaction.atomic():
                confirm(services.member(user, wid, "research", True))
        return response
    except Exception:
        if receipt:
            services.release(receipt)
        raise


@login_required
@require_POST
def download(request, wid):
    services.authorize(request.POST.get("rights") == "yes")
    ar = request.LANGUAGE_CODE == "ar"
    try:
        return generate(request.user, wid, request.POST.get("key"))
    except services.Limit:
        status = 429
        message = ("Check the plan, workspace capacity and monthly graphic allowance.",
                   "تحقق من الباقة وسعة المساحة والحد الشهري للرسوم.")
    except ValueError as error:
        if str(error) == "no_evidence":
            status = 422
            message = ("Add current first-party observations before creating a graphic.",
                       "أضف مشاهدات سارية تملك حقوقها قبل إنشاء الرسم.")
        else:
            status = 409
            message = ("Refresh the workspace and check the evidence before retrying.",
                       "حدّث المساحة وتحقق من الأدلة قبل إعادة المحاولة.")
    return HttpResponse(message[ar], status=status, content_type="text/plain; charset=utf-8")
