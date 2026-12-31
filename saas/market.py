"""Workspace library of permitted observations, grouped by the evidence behind each claim."""
from collections import Counter, defaultdict
from statistics import median
from datetime import datetime
import uuid
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.utils.timezone import now
from django.views.decorators.http import require_http_methods

import ledger
from . import jobs, services, tracking, channels
from .models import Membership, Observation


def compiled(ws):
    at = now()
    raw = Observation.objects.filter(workspace=ws, observed__lte=at, expires__gt=at,
                                     seq__lte=ws.revision).values_list("event", flat=True)
    for x in ledger.project(list(raw)):
        day = x.get("published_at")
        # A span between two observations does not prove uninterrupted ad delivery.
        distance = (datetime.fromisoformat(x["last_seen"]) - datetime.fromisoformat(x["first_seen"])).days
        yield dict(kind=x["kind"], title=x["hook"], provider=x["platform"], account=x["account"],
                   brand=x["brand"], brand_id=x.get("brand_id"), topic=x.get("topic"), format=x["format"],
                   format_id=x.get("format_id"), version=x.get("format_version"), age=x.get("age_day"),
                   media_type=x.get("media_type"), published_at=day, observed_at=x["observed_at"],
                   url=x["url"], source=x["source"], ref=x["id"], family=x["family"],
                   metric="views", value=x["views"], baseline=x["baseline"], lift=x["lift"],
                   outlier=x["outlier"], samples=x["prior_days"], cohort=x["peers"],
                   visual=x.get("visual"), offer=x.get("offer"), signals=x["signals"],
                   span=distance if x["kind"] == "ad" and x["first_id"] != x["id"] else None,
                   active=x.get("active"), first_seen=x["first_seen"], last_seen=x["last_seen"],
                   first=x["first_id"], creator=x.get("attribution_source") if x.get("attribution") in ("official", "partner") else None,
                   creator_type=x.get("attribution"))
    seen = set()
    for x in tracking.active(ws):
        key = (x.monitor_id, x.data["id"])
        if key in seen:
            continue
        seen.add(key)
        yield dict(x.data, ref=x.ref, restricted=x.monitor.provider != "news", span=None,
                   family=channels.headline_style(x.data["title"]), signals=[])


def summarize(rows):
    """Show descriptive comparisons only within the same account, format and medium."""
    groups, voices, seen = defaultdict(list), defaultdict(list), set()
    for row in rows:
        # Only the ledger produces age-matched baselines. Never pool likes, impressions or raw views.
        if row.get("lift") is not None and row.get("samples", 0) >= 3 and row.get("title"):
            key = tuple(row.get(field) for field in (
                "provider", "account", "brand", "brand_id", "kind", "media_type", "format",
                "format_id", "version", "age", "family"))
            groups[key].append(row)
        for signal in row["signals"]:
            phrase = " ".join(signal["text"].casefold().split())
            key = (signal["label"], phrase)
            if phrase and (key, row["ref"]) not in seen:
                seen.add((key, row["ref"]))
                voices[key].append((row, signal["text"]))
    rankings = []
    for key, items in groups.items():
        provider, account, brand, brand_id, kind, media, fmt, fmt_id, version, age, family = key
        days = {e["published_at"][:10] for e in items if e.get("published_at")}
        if len(days)<3:
            continue
        ordered = sorted(items, key=lambda e: (e["lift"], e["ref"]))
        rankings.append(dict(provider=provider, account=account, kind=kind, format=fmt,
                             brand=brand, brand_id=brand_id, media=media, format_id=fmt_id,
                             version=version, age=age, family=family, n=len(items), days=len(days),
                             ratio=median(e["lift"] for e in items),
                             low=ordered[0], high=ordered[-1]))
    rankings.sort(key=lambda x: (-x["ratio"], -x["days"], x["low"]["ref"]))
    repeats = [dict(label=key[0], text=items[0][1], count=len(items),
                    examples=sorted([pair[0] for pair in items], key=lambda e:e["ref"])[:3])
               for key,items in voices.items() if len(items)>1]
    repeats.sort(key=lambda x: (-x["count"], x["text"]))
    return dict(openings=rankings[:10], repeats=repeats[:10])


def research(ws, tab, query, order):
    entries = list(compiled(ws))
    categories = {
        "all": lambda e: True, "ads": lambda e: e["kind"]=="ad",
        "videos": lambda e: e["kind"]=="video", "outliers": lambda e: e.get("outlier"),
        "questions": lambda e: e["signals"], "creators": lambda e: e.get("creator"),
        "hooks": lambda e: e.get("title"),
        "news": lambda e: e["provider"]=="news",
    }
    if tab not in categories:
        raise ValueError("category")
    matches = [e for e in entries if query.casefold() in " ".join(str(e.get(k) or "") for k in
               ("title", "brand", "topic", "provider", "account", "format", "offer", "family", "signals")).casefold()]
    rows = [e for e in matches if categories[tab](e)]
    def sortkey(e):
        observed = datetime.fromisoformat(e["observed_at"]).timestamp()
        published = datetime.fromisoformat(e["published_at"]).timestamp() if e["published_at"] else 0
        return ({"recent": published, "seen": observed, "lift": e.get("lift") or 0,
                 "span": e["span"] if e["span"] is not None else -1}.get(order, published),
                observed, e["ref"])
    rows.sort(key=sortkey, reverse=True)
    formats = Counter(e["format"] for e in rows if e["format"])
    motifs = [(k,v,round(v*100/len(rows)),[e["ref"] for e in rows if e["format"]==k][:3])
              for k,v in formats.most_common(5)]
    today = now()
    windows = [Counter(), Counter()]
    for row in rows:
        if row["published_at"]:
            age = (today-datetime.fromisoformat(row["published_at"])).days
            if 0 <= age < 14:
                windows[age//7][row["format"]] += 1
    emerging = [(k,n,windows[1][k]) for k,n in windows[0].most_common()
                if k and n>=2 and n> windows[1][k] and sum(windows[1].values())>=3]
    return dict(results=rows, motifs=motifs, emerging=emerging, total=len(entries),
                **(summarize(rows) if tab in ("hooks", "questions") else {}),
                channels=len({(e["provider"],e["account"]) for e in rows}),
                measured=sum(e.get("lift") is not None for e in rows),
                navigation=[(name,sum(bool(test(e)) for e in matches)) for name,test in categories.items()])


@login_required
@require_http_methods(["GET", "POST"])
def explore(request, wid):
    from .views import failure
    from .social import SUPPORTED
    user = request.user
    try:
        ws = services.member(user, wid, "view")
    except services.Limit:
        return redirect(f"/app/{wid}/")
    member = Membership.objects.get(user=user, workspace=ws)
    can_track = ("monitor" in services.ROLES[member.role].split() and jobs.enabled()
                 and services.available(ws) and not services.over_capacity(ws))
    if request.method == "POST":
        try:
            data = request.POST
            services.authorize(can_track and data.get("consent") == "yes")
            code = data["provider"]
            if code not in ("news", *SUPPORTED):
                raise ValueError
            target = data["feed"] if code == "news" else data["target"].strip()
            tracking.follow(user, wid, code, target, int(data["interval"]))
            return redirect(f"/app/{wid}/#watch")
        except (ValueError, KeyError, services.Limit) as exc:
            failure(request, exc)
            return redirect(request.path)
    tab = request.GET.get("tab", "all")
    query = request.GET.get("q", "").strip()[:96]
    order = request.GET.get("order", "span" if tab=="ads" else "lift" if tab=="outliers" else "recent")
    try:
        report = research(ws, tab, query, order)
    except ValueError:
        return redirect(request.path)
    rows = report.pop("results")
    current = Paginator(rows, 12).get_page(request.GET.get("page"))
    return render(request, "saas/market.html", dict(report, w=ws, tab=tab, q=query, order=order,
        page=current, can_track=can_track, sources=SUPPORTED, feeds=channels.FEEDS,
        enabled=jobs.enabled(), ar=request.LANGUAGE_CODE=="ar", key=uuid.uuid4().hex))
