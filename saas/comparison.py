"""Build bounded, dated comparisons for an already authorized workspace."""

from datetime import datetime, timedelta
from unicodedata import normalize

from django.db.models import OuterRef, Subquery
from django.utils.timezone import now

import ledger
import postral
from .models import Monitor, Observation, Scan, Snapshot


def _card(title, kind, reason, **details):
    result = dict(title=title, kind=kind, reason=reason, before="", after="", idea="",
                  evidence=[], sources=[], source="", status="gap", new_campaign=False,
                  ref="", hook="", creator="", trend={}, expires="", can_propose=False)
    result.update(details)
    return result


def _articles(workspace, at, tr):
    """Only compare the two latest complete UTC days from a fresh successful scan."""
    watches = Monitor.objects.filter(workspace=workspace, approver__workspace=workspace,
                                     provider="wikimedia").order_by("target")
    scans = Scan.objects.filter(
        workspace=workspace, monitor_id=OuterRef("pk"), acquired__lte=at,
    ).order_by("-acquired", "-pk")
    pairs = {}
    for row in Snapshot.objects.filter(
        workspace=workspace, monitor__in=watches, acquired__lte=at, expires__gt=at,
        day__lt=at.date(),
    ).order_by("-day"):
        pair = pairs.setdefault(row.monitor_id, [])
        if len(pair) < 2:
            pair.append(row)
    for watch in watches.annotate(last_outcome=Subquery(scans.values('outcome')[:1]),
                                  last_scan=Subquery(scans.values('acquired')[:1])):
        title = tr("Wikipedia article views", "مشاهدات مقالة ويكيبيديا") + " · " + watch.target
        outcome, stamp = watch.last_outcome, watch.last_scan
        pair = pairs.get(watch.pk, [])
        if outcome == "failed" or watch.failures:
            yield _card(title, "article", tr("Latest scan failed.", "تعذّر آخر فحص."), status="failed")
        elif outcome != "ok" or len(pair) < 2:
            yield _card(title, "article", tr("Two usable days required.", "يلزم يومان من البيانات المتاحة."))
        elif (at - stamp > timedelta(hours=watch.interval + 6)
              or stamp.date() - pair[0].day > timedelta(days=2)):
            yield _card(title, "article", tr("Refresh this article.", "حدّث بيانات المقالة."), status="stale")
        elif pair[0].day - pair[1].day != timedelta(days=1):
            yield _card(title, "article", tr("Missing adjacent day.", "بيانات اليوم السابق مفقودة."))
        else:
            b, a = pair
            change = b.value - a.value
            yield _card(
                title, "article",
                tr(f"{change:+d} daily article views. Social engagement and ad activity are unknown.",
                   f"التغير في مشاهدات المقالة اليومية {change:+d}. لا تتوفر بيانات التفاعل الاجتماعي أو الإعلانات."),
                before=f"{a.day} · {a.value:,}", after=f"{b.day} · {b.value:,}",
                idea=tr("Check dated announcements before choosing a topic.",
                        "راجع الإعلانات المؤرخة قبل اختيار الموضوع."),
                status="changed" if change else "unchanged", trend={"pageviews": change},
                source=b.url, sources=[a.url, b.url], ref=b.ref, evidence=[a.ref, b.ref],
                expires=min(a.expires, b.expires).isoformat(),
            )


def _canonical(value):
    return " ".join(normalize("NFKC", value).casefold().split())


def _message_changed(left, right):
    return any(_canonical(left[k]) != _canonical(right[k])
               for k in ("hook", "text", "caption", "cta", "offer") if k in left and k in right)


def _cohort(row):
    return (row["platform"], row["account"], row["brand_id"] if "brand_id" in row else row["brand"],
            row["kind"])


def _opening(row):
    if row["kind"] == "video":
        return None
    hook = row["hook"]
    for field in ("text", "caption"):
        if row.get(field, "").startswith(hook):
            return {"field": field, "start": 0, "end": len(hook), "ref": row["id"]}
    return None


def _line(row, tr):
    values = [row["observed_at"], row["hook"][:120]]
    if row.get("campaign"):
        values.append(row["campaign"])
    if "active" in row:
        values.append(tr("active", "نشط") if row["active"] else tr("inactive", "غير نشط"))
    if row.get("google_status"):
        values.append(row["google_status"])
    for key, label in (("views", tr("views", "مشاهدة")), ("impressions", tr("impressions", "ظهور")),
                       ("clicks", tr("clicks", "نقرة"))):
        if row.get(key) is not None:
            values.append(f"{row[key]:,} {label}")
    return " · ".join(values)


def _observation(a, b, campaign, records, at, tr):
    title = " · ".join((b["brand"], b["platform"], b["account"]))
    card = _card(title, b["kind"], tr("A second dated observation is needed.", "يلزم رصد مؤرخ ثانٍ."),
                 after=_line(b, tr), source=b["source"], sources=[b["source"]],
                 evidence=[b["id"]], ref=b["id"], expires=records[b["id"]].expires.isoformat(),
                 hook=b["hook"][:120], url=b["url"], published=b["published_at"])
    if b.get("attribution") in ("official", "partner") and b.get("attribution_source"):
        card["creator"] = b["account"] + " · " + (
            tr("reported partner", "شريك بحسب المصدر") if b["attribution"] == "partner"
            else tr("official account", "حساب رسمي"))
        card["attribution_source"] = b["attribution_source"]
        card["sources"].append(b["attribution_source"])
    if not a:
        return card
    expires = min(records[a["id"]].expires, records[b["id"]].expires)
    card.update(before=_line(a, tr), evidence=[a["id"], b["id"]], expires=expires.isoformat())
    card["sources"].insert(0, a["source"])
    same = a["item_id"] == b["item_id"]
    changes = {}
    reasons = []
    if same:
        for metric, en, ar in (
            ("views", "views", "المشاهدات"), ("impressions", "impressions", "مرات الظهور"),
            ("clicks", "clicks", "النقرات"), ("shares", "shares", "المشاركات"),
            ("likes", "likes", "الإعجابات"), ("replies", "replies", "الردود"),
            ("saves", "saves", "مرات الحفظ"),
        ):
            if a.get(metric) is not None and b.get(metric) is not None:
                delta = b[metric] - a[metric]
                changes[metric] = delta
                if delta:
                    reasons.append(f"{tr(en, ar)} {delta:+d}")
        if b["kind"] == "ad" and any(
            k in a and k in b and a[k] != b[k] for k in ("active", "google_status")
        ):
            reasons.append(tr("Reported ad status changed.", "تغيرت حالة الإعلان بحسب المصدر."))
    if _message_changed(a, b):
        reasons.append(tr("Message changed.", "تغيرت الرسالة."))
    if campaign:
        reasons.append(tr("First appearance of this campaign label in retained coverage. Launch date unknown.",
                          "أول ظهور لهذا الاسم في السجل المتاح. تاريخ إطلاق الحملة غير معلوم."))
    stale = at - records[b["id"]].observed > timedelta(hours=24)
    if stale:
        reasons.append(tr("Historical comparison. Latest observation exceeds 24 hours.",
                          "مقارنة تاريخية. مرّ أكثر من ٢٤ ساعة على آخر رصد."))
    card.update(status="stale" if stale else ("changed" if reasons else "unchanged"),
                reason=" · ".join(reasons) or tr("No change in comparable fields.", "لم تتغير الحقول القابلة للمقارنة."),
                new_campaign=campaign and not stale, trend=changes)
    span = _opening(b)
    if span:
        card["span"] = span
        card["can_propose"] = not stale
        topic = b["topic"]
        card["draft"] = tr(f"What would you check first about {topic}?",
                           f"ما أول شيء تتحقق منه بشأن {topic}؟")
        card["idea"] = tr(
            f'Compare “{card["hook"]}” with “{card["draft"]}” using the same audience, offer and duration. Measure clicks per impression.',
            f'قارن «{card["hook"]}» مع «{card["draft"]}» لنفس الجمهور والعرض والمدة. قس نسبة النقرات إلى الظهور.')
    else:
        card["idea"] = (tr("A timed video excerpt is required.", "يلزم مقطع فيديو محدد التوقيت.")
                        if b["kind"] == "video" else
                        tr("No matching opening in the cited text.", "لا توجد افتتاحية مطابقة في النص الموثق."))
    return card


def compare(workspace, lang="en"):
    """Return current evidence only. Callers enforce role, subscription and usage."""
    at = now()
    def tr(en, ar):
        return ar if lang == "ar" else en

    records = {r.ref: r for r in Observation.objects.filter(
        workspace=workspace, seq__lte=workspace.revision, acquired__lte=at,
        observed__lte=at, expires__gt=at,
    ).order_by("observed", "ref")}
    archive = {}
    latest = ledger.project([r.event for r in records.values()], archive)
    prior, seen, transitions = {}, set(), {}
    for row in archive.values():
        group = _cohort(row)
        previous = prior.get(group)
        tag = _canonical(row.get("campaign", ""))
        if (tag and previous and previous.get("campaign")
                and previous["observed_at"] < row["observed_at"]
                and (group, tag) not in seen and _message_changed(previous, row)):
            transitions[row["id"]] = previous
        if tag:
            seen.add((group, tag))
        prior[group] = row

    cards = list(_articles(workspace, at, tr))
    from .tracking import active
    news = sorted(active(workspace, public_only=True),
                  key=lambda s: s.data["published_at"], reverse=True)
    for record in news[:6]:
        d = record.data
        cards.append(_card(d["title"], "story",
            tr("A published headline. No audience metric was supplied.",
               "عنوان منشور دون مقياس لتفاعل الجمهور."),
            before=d["account"] + " · " + d["published_at"], after=d["author"] + " · " + d["license"],
            evidence=[record.ref], source=d["url"], ref=record.ref, status="published",
            expires=record.expires.isoformat()))
    for row in sorted(latest, key=ledger.chronology, reverse=True):
        previous = archive.get(row["previous_id"])
        transition = transitions.get(row["id"])
        pair = previous or transition
        campaign = bool(transition and pair.get("campaign") and _message_changed(pair, row))
        cards.append(_observation(pair, row, campaign, records, at, tr))
    priority = {"published": 2, "failed": 0, "changed": 1, "stale": 2, "gap": 3, "unchanged": 4}
    return sorted(cards, key=lambda card: (priority[card["status"]], not card["new_campaign"]))[:20]


def propose(workspace, ref, brand, account, when, lang="en"):
    """Owner-facing pending draft. No CLI, scheduler, publication or delivery."""
    card = next((c for c in compare(workspace, lang) if c["ref"] == ref and c["can_propose"]), None)
    if not card:
        raise ValueError("comparison_unavailable")
    scheduled = datetime.fromisoformat(ledger.stamp(when))
    if not now() < scheduled < datetime.fromisoformat(card["expires"]):
        raise ValueError("outside_evidence_window")
    proposal = postral.make(brand, account, card["draft"], {
        "id": ref, "url": card["url"], "source": card["source"],
    })
    return {"proposal": proposal, "evidence": card["evidence"], "expires": card["expires"],
            "schedule": {"approval": "pending", "suggested_at": scheduled.isoformat()},
            "feedback": {"observed_delta": card["trend"], "metric": "clicks_per_impression",
                         "result": None, "status": "awaiting_controlled_test"}}
