"""Portable, evidence-linked MedScale edition with a review-only draft handoff."""
from functools import lru_cache
import json
from pathlib import Path
from django.http import Http404, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

import postral

NAV = [
    ("Product", "المنتج"), ("Competitors", "المنافسون"), ("Positioning", "التموضع"),
    ("Accounts", "الحسابات"), ("Content", "المحتوى"), ("Patterns", "الأنماط"),
    ("Questions", "الأسئلة"), ("Opportunities", "الفرص"), ("Ad concepts", "أفكار الإعلانات"),
    ("Calendar", "التقويم"), ("Recommendation", "التوصية"), ("Postral drafts", "مسودات بوسترال"),
]
KINDS = {
    "observed": ("Observed", "مرصود"), "proposal": ("Proposal", "مقترح"),
    "gap": ("Unverified", "غير مؤكد"), "inference": ("Interpretation", "استنتاج"),
}


@lru_cache(maxsize=1)
def edition():
    return json.loads(Path(__file__).with_name("medscale.json").read_text(encoding="utf8"))


def reading(language, topic=None, offline=False):
    record = edition()
    sources = {s["id"]: dict(s, name=s["label"][language]) for s in record["sources"]}
    days = {d["day"]:d["proposal"] for d in record["drafts"] if d["language"] == language}
    ar = language == "ar"
    sections = []
    for index, raw in enumerate(record["sections"]):
        cards = []
        for n, item in enumerate(raw["items"], 1):
            card = dict(title=item["title"][language], body=item["body"][language],
                        evidence=[sources[r] for r in item["evidence"]], url=item.get("url"),
                        quality=item["quality"], kind=KINDS[item["quality"]][ar])
            if raw["id"]=="calendar":
                card.update(draft=days[n]["draft"]["body"], day=n)
            cards.append(card)
        sections.append(dict(id=raw["id"], position=f"{index+1:02d}", name=NAV[index][ar],
                             title=raw["title"][language], summary=raw["summary"][language], items=cards))
    current = next((s for s in sections if s["id"]==topic), None)
    if topic and not current:
        raise Http404
    return dict(ar=ar, lang=language, as_of=record["as_of"], total=len(sources),
                navigation=sections, current=current, offline=offline,
                parts=[current] if current else sections)


@require_GET
def report(request, topic="product"):
    return render(request,"saas/showcase.html",
                  reading(request.LANGUAGE_CODE, None if topic == "full" else topic))


@require_GET
def export(request, lang, day):
    item = next((d for d in edition()["drafts"] if d["day"]==day and d["language"]==lang), None)
    if not item:
        raise Http404
    postral.verify(item["proposal"])
    response = JsonResponse(item["proposal"], json_dumps_params={"ensure_ascii":False})
    response["Content-Disposition"] = f'attachment; filename="medscale-day-{day:02}-{lang}.json"'
    return response
