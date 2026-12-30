"""Four read-only analyst decisions over one scored, revision-pinned projection."""
from collections import Counter
from datetime import date, timedelta
from fractions import Fraction

import creative


def _observation(row):
    return row.get("observed_at") or row.get("last_seen") or row["date"]


def _ref(row):
    return dict(id=row["id"], raw_id=row.get("raw_id", row["id"]), brand=row["brand"],
                account=row["account"], platform=row["platform"], hook=row["hook"],
                format=row["format"], family=row["family"], date=row["date"],
                observed_at=_observation(row), source=row.get("url") or row["source"])


def _measured(row):
    return dict(_ref(row), views=row["views"], baseline=row.get("baseline"),
                lift=row.get("lift"), peers=row.get("peers", []),
                prior_days=row.get("prior_days"), age_day=row.get("age_day"),
                outlier=bool(row.get("outlier")))


def _ratio(row):
    # Never sort the rounded display lift. V2 supplies the exact value in quarters.
    q = row.get("baseline_quarters")
    return (Fraction(row["views"] * 4, q) if q else
            Fraction(row["views"], 1) / Fraction(str(row["baseline"])))


def _diagnose(rows, tr, cite):
    experiments = [
        tr("Open with a question instead of a statement. Compare three-second retention.",
           "ابدأ بسؤال بدل الجملة الخبرية. قارن نسبة من واصلوا المشاهدة بعد ثلاث ثوانٍ."),
        tr("Show the result in the first frame. Compare the share of viewers who finish.",
           "أظهر النتيجة في أول لقطة. قارن نسبة من يشاهدون المقطع كاملًا."),
        tr("Add one short caption to the opening. Compare saves per thousand views.",
           "أضف سطرًا قصيرًا في البداية. قارن عدد مرات الحفظ لكل ألف مشاهدة."),
    ]
    control = tr("Split the same audience evenly. Keep the rest fixed. Read both at 48 hours.",
                 "قسّم الجمهور نفسه بالتساوي وثبّت بقية العوامل. قارن النسختين بعد ٤٨ ساعة.")
    posts = []
    for r in sorted(rows, key=lambda x: x["id"]):
        # A legacy post has no known observation age. Do not relabel its lift.
        if r.get("age_day") is None:
            note = tr("Age unavailable. Publication-day comparison only.",
                      "عمر المنشور عند القياس مجهول. المقارنة حسب يوم النشر فقط.")
        elif r["lift"] is None:
            note = tr("No reliable comparison. Need three earlier matched days and a positive median.",
                      "لا تتوفر مقارنة موثوقة. نحتاج إلى ثلاثة أيام سابقة مماثلة ووسيط موجب.")
        else:
            note = tr("Descriptive comparison. Timing and distribution may differ.",
                      "مقارنة وصفية. قد يختلف توقيت النشر والتوزيع.")
        posts.append(dict(_measured(r), uncertainty=note,
                          published_at=r.get("published_at") or r["date"]))
    posts.sort(key=lambda p: p["published_at"], reverse=True)
    posts = posts[:3]
    for p, action in zip(posts, experiments):
        cite(p)
        p["experiment"] = action + " " + control
    return dict(posts=posts, insufficient=len(posts) < 3 or any(
        p["age_day"] is None or p["lift"] is None for p in posts))


def _competitors(rows, tr, cite):
    raw = sorted((r for r in rows if r["views"] is not None),
                 key=lambda r: (-r["views"], r["id"]))[:10]
    scored = [r for r in rows if r.get("lift") is not None and r.get("baseline")]
    ranked = sorted(scored, key=lambda r: (-_ratio(r), r["id"]))
    relative = ranked[:10]
    for r in raw + relative:
        cite(r)
    # Compare against weak instances of the exact same format across the eligible pool.
    counts = Counter(r["format"] for r in relative if _ratio(r) > 1)
    patterns = []
    for fmt, n in sorted(counts.items(), key=lambda p: (-p[1], p[0])):
        if n < 2:
            continue
        examples = [r["id"] for r in relative if r["format"] == fmt and _ratio(r) > 1]
        counter = next((r for r in reversed(ranked) if r["format"] == fmt and _ratio(r) < 1), None)
        if counter:
            cite(counter)
        patterns.append(dict(format=fmt, count=n, examples=examples,
                             counterexample=_measured(counter) if counter else None))
    return dict(raw=list(map(_measured, raw)), relative=list(map(_measured, relative)),
                scored=len(scored), missing=len(rows)-len(scored), patterns=patterns,
                insufficient=len(raw) < 10 or len(relative) < 10,
                caution=tr("A repeated format can also underperform. Verify the matched examples.",
                           "قد يضعف أداء القالب المتكرر أيضًا. راجع الأمثلة المشابهة."))


def _ideas(rows, tr, cite, language, product, cutoff):
    by_id = {r["id"]: r for r in rows}
    briefs = creative.sprint(rows, product, language)["briefs"]
    ideas = []
    used = set()
    for i, brief in enumerate(briefs):
        row = by_id.get(brief["source_id"])
        if row:
            used.add(row["id"])
            cite(row)
        opening=brief["script"][0]["line"]
        if any(item["opening"]==opening for item in ideas):
            opening=tr(f"What would you check before choosing {product}?",
                       f"ما الذي تتحقّق منه قبل اختيار {product}؟")
            brief["script"][0]["line"]=opening
        ideas.append(dict(title=brief["angle"], opening=opening,
                          shots=brief["script"], basis=brief["basis"],
                          evidence=_ref(row) if row else None, hypothesis=row is None))
    # A fifth concept tests whether the viewer can recall a product detail without a cue.
    related = [r for r in rows if r["id"] not in used and
               creative._tokens(product) & creative._tokens(r["topic"] + " " + r["hook"])]
    row = max(related, key=lambda r: (_observation(r), r["id"]), default=None)
    if row:
        cite(row)
    opening = tr(f"Can you spot the missing detail on {product}?",
                 f"هل تلاحظون التفصيل المخفي في {product}؟")
    shots = [dict(time="0–3s", line=opening, shot=tr("Cover one detail with a card.",
                                                   "غطّ تفصيلًا واحدًا ببطاقة.")),
             dict(time="3–8s", line=tr("Take another look before I move the card.",
                                       "ألقوا نظرة ثانية قبل أن أرفع البطاقة."),
                  shot=tr("Hold a still close-up for five seconds.",
                          "ثبّت اللقطة المقرّبة لخمس ثوانٍ.")),
             dict(time="8–15s", line=tr("Did you remember it? What gave it away?",
                                       "هل تذكّرتموه؟ كيف عرفتم؟"),
                  shot=tr("Slide the card away and replay the reveal.",
                          "اسحب البطاقة ثم أعد لقطة الكشف."))]
    ideas.append(dict(title=tr("Spot the detail", "اكتشف التفصيل"), opening=opening, shots=shots,
                      basis=tr("Related topic. Test recall of one detail.",
                               "موضوع ذو صلة. اختبر تذكّر تفصيل واحد.") if row else
                            tr("No matching example. Test the premise first.",
                               "لا يوجد مثال مطابق. اختبر الفرضية أولًا."),
                      evidence=_ref(row) if row else None, hypothesis=row is None))
    for i, idea in enumerate(ideas, 1):
        idea["shoot_on"] = str(cutoff + timedelta(days=i)) if cutoff else None
    return dict(concepts=ideas, insufficient=any(x["hypothesis"] for x in ideas),
                caution=tr("These are draft tests. Verify the product, wording and permissions before filming.",
                           "هذه مسودات للتجربة. تحقّق من المنتج والصياغة والأذونات قبل التصوير."))


def _ads(rows, tr, cite, product):
    ads = []
    for r in rows:
        known = bool(r.get("published_at"))
        begin = r["published_at"][:10] if known else r.get("first_seen") or r["date"]
        end = _observation(r)[:10]
        span = (date.fromisoformat(end) - date.fromisoformat(begin)).days + 1
        ads.append(dict(_ref(r), start=begin, end=end, days=span, known_start=known,
                        first_id=r.get("first_id") or r["id"]))
    ads.sort(key=lambda ad: (-ad["days"], ad["id"]))
    for ad in ads:
        cite(ad)
    scripts = []
    variants = [
        (tr("Demonstration", "عرض عملي"),
         tr(f"How does {product} work? Watch my hands. Here is the step I would check first.",
            f"كيف يعمل {product}؟ تابعوا حركة يدي. هذه أول خطوة أحب التأكد منها."),
         tr("Show the step in one take. End on the actual result.",
            "صوّر الخطوة في لقطة متصلة. اختم بالنتيجة الفعلية.")),
        (tr("Comparison", "مقارنة"),
         tr(f"Would you switch to {product}? Compare these two attempts. Which fits your routine?",
            f"هل تفكّرون في تجربة {product}؟ قارنوا المحاولتين. أيهما تناسب يومكم؟"),
         tr("Match the framing and conditions. Play both attempts side by side.",
            "ثبّت زاوية التصوير والظروف واعرض المحاولتين جنبًا إلى جنب.")),
        (tr("Buyer question", "سؤال المشتري"),
         tr(f"Before choosing {product}, what would you inspect? Pause here. Is that the detail you need?",
            f"قبل اختيار {product}، ما الذي تودّون فحصه؟ توقّفوا هنا. هل هذا ما تبحثون عنه؟"),
         tr("Zoom in on one verified detail. Hold it long enough to inspect.",
            "قرّب الصورة على تفصيل موثّق واترك وقتًا لفحصه.")),
    ]
    if ads:
        for i, (title, line, shot) in enumerate(variants):
            ad = ads[i % len(ads)]
            scripts.append(dict(title=title, line=line, shot=shot, source_id=ad["id"],
                                basis=tr(f"Test against the observed {ad['format']} format.",
                                         f"اختبر النسخة مقارنة بالقالب المرصود «{ad['format']}». ")))
    return dict(ads=ads, scripts=scripts, insufficient=len(ads) < 3,
                caution=tr("Windows include both UTC dates. Sightings cannot establish continuous delivery or profit.",
                           "تحتسب الفترات يومي البداية والنهاية بالتوقيت العالمي. الرصد لا يثبت العرض المتواصل أو الربح."))


def run(view, name, a):
    """The caller selects historical projections. This layer never recalculates a baseline."""
    language = a.get("language", "en")
    if language not in ("en", "ar"):
        raise ValueError("Choose en or ar")
    def tr(en, ar):
        return ar if language == "ar" else en
    stamp = a.get("as_of", view["as_of"])
    cutoff = date.fromisoformat(stamp) if stamp != "unknown" else None
    if cutoff and str(cutoff) != stamp:
        raise ValueError("Use YYYY-MM-DD")
    product = a.get("product") or tr("your product", "المنتج")
    brand = a.get("brand")
    rows = [r for r in view["rows"] if (not brand or r["brand"] == brand)
            and (not cutoff or _observation(r)[:10] <= stamp)]
    if name == "meta_ads":
        rows = [r for r in rows if r["kind"] == "ad" and
                r["platform"].strip().casefold() in
                {"meta", "facebook", "instagram", "meta ads", "facebook ads", "instagram ads"}]
    else:
        rows = [r for r in rows if r["kind"] != "ad"]
    latest = max((_observation(r)[:10] for r in rows), default=None)
    evidence = {}
    def cite(row):
        for key in (row["id"], row.get("first_id"), *row.get("peers", [])):
            if key:
                evidence[key] = None
    if name == "diagnose":
        result = _diagnose(rows, tr, cite)
    elif name == "competitors":
        result = _competitors(rows, tr, cite)
    elif name == "ideas":
        if cutoff and (date.max-cutoff).days < 5:
            raise ValueError("Choose a day with room for five shoot dates")
        result = _ideas(rows, tr, cite, language, product, cutoff)
    elif name == "meta_ads":
        result = _ads(rows, tr, cite, creative._name(product, 60))
    else:
        raise ValueError("Unknown scenario")
    result.update(language=language, coverage=len(rows), latest=latest,
                  stale=bool(cutoff and latest and (cutoff-date.fromisoformat(latest)).days > 7),
                  legacy=any(not r.get("observed_at") for r in rows))
    return dict(items=[result], evidence=list(evidence), as_of=stamp)
