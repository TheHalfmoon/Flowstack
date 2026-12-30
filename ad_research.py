"""Evidence-bound advertising research over a Flowstack observation archive.

This reader has no transport or storage. The caller supplies one workspace's
projected observations, including historical ones, and optional scan failures.
"""
from collections import defaultdict
from datetime import date
import re
import unicodedata


_PLATFORMS = {
    "google": {"google", "google ads"},
    "meta": {"meta", "meta ads", "facebook", "facebook ads", "instagram", "instagram ads"},
}
_LABELS = {
    "unknown": ("No explicit status", "الحالة غير معروفة"),
    "active": ("Reported active", "نشط حسب السجل"),
    "inactive": ("Reported inactive", "غير نشط حسب السجل"),
    "enabled": ("Enabled in Google Ads", "مفعّل في إعلانات Google"),
    "paused": ("Paused in Google Ads", "متوقف مؤقتًا في إعلانات Google"),
    "removed": ("Removed in Google Ads", "تمت إزالته من إعلانات Google"),
}
_SEARCH = ("account", "brand", "campaign", "hook", "text", "caption",
           "topic", "format", "offer", "cta", "landing", "url")


def _day(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Use YYYY-MM-DD")
    date.fromisoformat(value)
    return value


def _fold(value):
    text = unicodedata.normalize("NFKD", value.casefold())
    return "".join(c for c in text if c != "ـ" and unicodedata.category(c) != "Mn")


def _options(args):
    if not isinstance(args, dict) or set(args) - {
        "provider", "brand", "account", "language", "as_of", "q", "failed_scans", "offset", "limit"
    }:
        raise ValueError("Unknown ad research argument")
    if args.get("provider") not in ("google", "meta") or args.get("language", "en") not in ("en", "ar"):
        raise ValueError("Choose google or meta and en or ar")
    for key, max_length in (("account", 128), ("brand", 128), ("q", 500)):
        if key in args:
            value = args[key]
            if not isinstance(value, str) or not value.strip() or len(value) > max_length:
                raise ValueError("Invalid " + key)
    if "as_of" in args:
        _day(args["as_of"])
    scans = []
    if "failed_scans" in args:
        scans = args["failed_scans"]
        if "account" not in args or not isinstance(scans, list) or not 1 <= len(scans) <= 5:
            raise ValueError("Give an account and one to five failed scan dates")
        if len({_day(d) for d in scans}) != len(scans):
            raise ValueError("Repeated failure date")
    for key, lower, upper in (("offset", 0, 100_000_000), ("limit", 1, 100)):
        if key in args and (type(args[key]) is not int or not lower <= args[key] <= upper):
            raise ValueError("Invalid " + key)
    query = _fold(args.get("q", "").strip())
    if "q" in args and not query:
        raise ValueError("Empty search term")
    return query, sorted(d for d in scans if d <= args.get("as_of", "9999-12-31"))


def _status(row, provider):
    # Google enablement is a configured state. It says nothing about delivery.
    if provider == "google":
        value = row.get("google_status")
        if value is None:
            return None
        if value not in ("ENABLED", "PAUSED", "REMOVED"):
            raise ValueError("Invalid Google ad status")
        return value.lower()
    if "active" not in row:
        return None
    if type(row["active"]) is not bool:
        raise ValueError("Invalid Meta ad status")
    return "active" if row["active"] else "inactive"


def _span(events):
    first, latest = events[0], events[-1]
    if "observed_at" in latest:
        begin, end = first["observed_at"][:10], latest["observed_at"][:10]
    else:
        begin, end = first["date"], latest.get("last_seen", first["date"])
    days = (date.fromisoformat(end) - date.fromisoformat(begin)).days + 1
    if days < 1:
        raise ValueError("Reversed advertising interval")
    return begin, end, days


def _match(row, query):
    if query in _fold(row.get("raw_id", row["id"])):
        return True
    return any(query in _fold(row.get(k, "")) for k in _SEARCH)


def _describe(events, provider, scans, ar, span, match_id):
    latest = events[-1]
    legacy = "observed_at" not in latest
    first, last, days = span
    gaps = [d for d in scans if d >= first]
    changes = []
    status, status_record = "unknown", {}
    for row in events:
        explicit = _status(row, provider)
        if explicit:
            if explicit != status:
                changes.append(dict(status=explicit, id=row["id"], observed_at=row.get("observed_at")))
            status, status_record = explicit, row

    label = _LABELS[status][ar]
    title = "Google Ads" if provider == "google" else "Meta Ads"
    count = None if legacy else len(events)
    if ar:
        interval = "فترة السجل القديم" if legacy else "الفترة بين أول رصد وآخر رصد"
        summary = f"{title} · {label} · {interval} بالأيام {days} · تواريخ الفحص المتعذر {len(gaps)}"
        notice = "الحالة تخص آخر سجل صريح. تعذّر الفحص لا يغيّرها. لا تثبت الفترة استمرار العرض أو الربحية."
    else:
        interval = "Legacy date span" if legacy else "First to last sighting"
        summary = f"{title} · {label} · {interval} ({days} d) · Failed scan dates ({len(gaps)})"
        notice = ("Status reflects the last explicit record. A failed scan leaves it unchanged. "
                  "The span cannot establish continuous delivery or profit.")
    return dict(
        provider=provider, platform=latest["platform"], account=latest["account"],
        brand=latest["brand"], raw_id=latest.get("raw_id", latest["id"]),
        id=latest["id"], first_id=events[0]["id"], matched_id=match_id,
        source=latest["source"], url=latest.get("url"), hook=latest["hook"],
        format=latest["format"], campaign=latest.get("campaign"), landing=latest.get("landing"),
        published_at=latest.get("published_at"), first_seen=first, last_seen=last,
        days=days, span_basis="legacy_dates" if legacy else "observed",
        sightings=count, observed_dates=None if legacy else len({x["observed_at"][:10] for x in events}),
        creative_variants=len({(x["hook"], x["format"]) for x in events}),
        status=status, status_label=label, status_id=status_record.get("id"),
        status_observed_at=status_record.get("observed_at"), status_source=status_record.get("source"),
        status_changes=changes, missing_scans=gaps,
        google_status=status_record.get("google_status") if provider == "google" else None,
        meta_active=status_record.get("active") if provider == "meta" else None,
        views=latest["views"], impressions=latest.get("impressions"), clicks=latest.get("clicks"),
        spend=None, profitability=None, summary=summary, notice=notice,
        evidence=[row["id"] for row in events],
    )


def analyze(rows, args):
    """Rank the in-scope ad histories by observed span, views and latest citation ID."""
    query, failures = _options(args)
    provider = args["provider"]
    ar = args.get("language") == "ar"
    cutoff = args.get("as_of", "9999-12-31")
    horizon = max(failures, default="")
    groups = defaultdict(list)
    for row in rows:
        if row["kind"] != "ad" or row["platform"].casefold() not in _PLATFORMS[provider]:
            continue
        if any(row[k] != args[k] for k in ("account", "brand") if k in args):
            continue
        if "observed_at" in row:
            if "item_id" not in row or "raw_id" not in row:
                raise ValueError("Use the projected archive, not raw import rows")
            seen = row["observed_at"][:10]
            identity = ("history", row["item_id"])
        else:
            seen = row.get("last_seen", row["date"])
            identity = ("legacy", row["id"])
        if seen <= cutoff:
            horizon = max(horizon, seen)
            groups[identity].append(row)

    # Build translated summaries and full citation lists only for the requested page.
    ranked = []
    for events in groups.values():
        events.sort(key=lambda r: (r.get("observed_at", ""), r["id"]))
        match_id = None
        if query:
            match_id = next((r["id"] for r in reversed(events) if _match(r, query)), None)
            if match_id is None:
                continue
        span = _span(events)
        views = events[-1]["views"]
        key = (-span[2], -views if views is not None else 1, events[-1]["id"])
        ranked.append((key, events, span, match_id))
    ranked.sort(key=lambda entry: entry[0])
    start = args.get("offset", 0)
    page = [_describe(events, provider, failures, ar, span, match_id)
            for _, events, span, match_id in ranked[start:start + args.get("limit", 50)]]
    evidence = [ref for item in page for ref in item["evidence"]]
    return dict(items=page, evidence=evidence, as_of=args.get("as_of", horizon or "unknown"))
