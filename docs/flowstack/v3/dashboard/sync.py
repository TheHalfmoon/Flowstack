"""Check the standalone English / Arabic review against the acceptance CSV."""
import argparse
import csv
import io
from html import escape
from pathlib import Path
import re


def require(value, message):
    if not value:
        raise ValueError(message)


def sync(csv_text, root):
    reader = csv.reader(io.StringIO(csv_text))
    fields = next(reader)
    rows = list(reader)
    require(fields == "id phase technical_status commercial_status english_check arabic_check journey_en journey_ar evidence_en evidence_ar gate_en gate_ar sources source_sha".split(), "Unexpected header")
    require(len(rows) == 20, "Expected 20 journeys")
    for i, row in enumerate(rows, 1):
        require(len(row) == len(fields) and row[0] == f"J{i:02}", "Wrong row or identifier")
        require(all(s.strip() and s[0] not in "=+-@" for s in row), "Check exported cells")
        require(row[1] in ("discover", "account", "research", "team", "billing"), row[0])
        require(row[2] in ("tested", "partial", "render", "sample", "fixture"), row[0])
        require(row[3] in ("blocked", "pending"), "New decision requires independent review")
        require(all(s in ("open", "render", "sample", "tested") for s in row[4:6]), row[0])
        require(all(re.search(r"[\u0600-\u06ff]", s) for s in row[7:12:2]), "Missing Arabic")
        require(re.fullmatch(r"[a-f0-9]{40}", row[-1]) and row[-1] == rows[0][-1], "Mixed source revisions")
        for ref in row[-2].split("|"):
            require(re.fullmatch(r"[A-Za-z0-9_./-]+", ref) and not ref.startswith("/") and ".." not in ref, ref)
            require((root / ref).is_file(), ref)
    return render([dict(zip(fields, row)) for row in rows])


CSS = """
:root{--ink:#15342e;--forest:#124739;--mint:#c0f39b;--paper:#f5f7f2;--rule:#cedad2;--muted:#4c655e;font:16px/1.55 system-ui,sans-serif;background:var(--paper);color:var(--ink)}
*{box-sizing:border-box}
body,h1,h2,h3,p{margin:0}
body{overflow-wrap:anywhere}
.wrap{width:min(1160px,92%);margin:auto}
header,.row,.controls,.hero,.legend,.evidence,.labels,.steps{display:flex;align-items:center;gap:1rem;flex-wrap:wrap}
header,.row,.hero{justify-content:space-between}
header{padding-block:1.35rem}
.brand{display:flex;align-items:center;gap:.45rem;font-size:1.4rem;font-weight:750;letter-spacing:-.05em}
button,input,select{font:inherit;background:white;color:var(--ink);border:1px solid #83998f;border-radius:.55rem;min-height:2.7rem;padding:.55rem .8rem;max-width:100%}
button,summary,select{cursor:pointer}
button:hover,button[aria-pressed=true]{color:white;background:var(--forest)}
a{color:var(--forest);text-underline-offset:.22em}
:focus-visible{outline:3px solid #a33f13;outline-offset:3px}
.hero{padding:clamp(1.4rem,4vw,3rem);border-radius:1.35rem;background:var(--ink);color:white;gap:2rem}
.hero>div:first-child{flex:2 1 26rem}
h1{font-size:clamp(2.1rem,5vw,3.7rem);line-height:1.07;letter-spacing:-.047em;margin-block:.7rem 1rem;text-wrap:balance}
.hero p{color:#d3e8dc;max-width:67ch}
.hero .flag{font-size:.85rem;letter-spacing:.05em;color:#ffddb4;font-weight:700}
.metric{border-inline-start:1px solid #628175;padding-inline-start:2rem;flex:1 1 13rem}
.metric strong{display:block;color:var(--mint);font-size:3.75rem;line-height:1.1;letter-spacing:-.05em;font-variant-numeric:tabular-nums}
.metric small{display:block;font-size:.9rem;color:#d8ece3;margin-block-start:.5rem}
.steps{margin-block:2rem 1rem;gap:.6rem}
.steps span{flex:1 1 auto;display:flex;align-items:center;justify-content:space-between;gap:.65rem;font-weight:600}
.steps b{font-size:.85rem;padding-inline:.45rem;background:#829d8c25;border-radius:.25rem}
.controls{padding-block:1rem;align-items:end;border-block:1px solid var(--rule)}
label{font-size:.88rem;color:var(--muted);font-weight:650;flex:1 1 11rem;min-width:0}
label:first-child{flex:2 1 15rem}
label :is(input,select){display:block;width:100%;margin-block-start:.36rem;font-size:1rem;font-weight:400}
#reset{font-size:.94rem}
.row{margin-block:1.45rem .85rem}
.row h2{font-size:1.2rem}
.legend{gap:.55rem}
.legend button{font-size:.85rem;min-height:2.3rem}
details{border:1px solid var(--rule);border-radius:.8rem;background:white;margin-block:.58rem}
details[open]{border-color:#819a8a}
summary{display:grid;grid-template-columns:3.8rem minmax(0,1fr) minmax(10rem,.45fr) minmax(9rem,.39fr) 1.6rem;align-items:center;gap:1rem;padding:1rem 1.3rem;list-style:none}
summary::-webkit-details-marker{display:none}
summary:hover strong{text-decoration:underline;text-underline-offset:.24rem}
summary::after{content:"+";font-size:1.45rem;text-align:center}
details[open] summary::after{content:"−"}
.code{font:600 .82rem ui-monospace,monospace;color:var(--muted)}
.pill{display:inline-block;justify-self:start;border-radius:.42rem;font-size:.84rem;font-weight:650;padding:.28rem .59rem;background:#e8f1eb;color:#294e3d}
.blocked,.fixture{background:#ffe9d7;color:#843613}
.pending,.partial{background:#eeeef8;color:#443f72}
.panel{margin-inline:1.3rem;padding:1.1rem 0 1.45rem;border-block-start:1px solid var(--rule)}
.evidence{align-items:flex-start;gap:1rem 2rem}
.evidence>div{flex:1 1 18rem}
h3{font-size:.88rem;color:var(--muted);margin-block-end:.32rem}
.labels{margin-block-start:1.2rem;font-size:.9rem;color:var(--muted);gap:.55rem 1.2rem}
.sources a{font: .85rem ui-monospace,monospace}
.note{font-size:.92rem;color:var(--muted);margin-block:1rem}
footer{padding-block:1rem 3rem}
[dir=rtl] body{font-family:Tahoma,Arial,sans-serif;line-height:1.8}
[dir=rtl] h1{letter-spacing:normal;line-height:1.38}
[dir=rtl] .brand{font-family:system-ui,sans-serif}
@media(max-width:50rem){
  summary{grid-template-columns:1fr 1fr 1.6rem;gap:.6rem;padding:1rem}
  summary .code{grid-column:1/3}
  summary strong{grid-column:1/4}
  summary::after{grid-column:3;grid-row:1}
  summary .pill{font-size:.8rem}
  .metric{padding-inline-start:1rem}
}
@media(max-width:33rem){
  .steps span{flex-basis:40%;font-size:.9rem}
  label{flex-basis:100%}
  .legend{gap:.35rem}
  .pill{padding:.22rem .36rem}
}
@media print{
  .controls,.steps,header .actions,.legend,#csv{display:none}
  details{break-inside:avoid}
  body,.hero,.hero p,.metric strong,.metric small,.hero .flag{background:white;color:black}
}

.controls input,.locale input {min-height:0;inline-size:1.15rem;block-size:1.15rem;accent-color:var(--forest);cursor:pointer}
.locale,.pick {display:inline-flex;align-items:center;gap:.45rem;cursor:pointer;border:1px solid #9aada1;border-radius:.55rem;padding:.52rem .72rem;background:white}
.locale:has(:checked),.pick:has(:checked) {background:#d8efcb;color:var(--ink);border-color:var(--forest)}
.languages {display:flex;gap:.5rem;flex-wrap:wrap}
.languages .locale {white-space:nowrap;flex:0 0 auto}
body:has(#english:checked) .arabic,body:has(#arabic:checked) .english {display:none}
.controls fieldset {display:flex;gap:.5rem;flex-wrap:wrap;padding:.5rem 0;border:0;width:100%;min-width:0;margin:0}
.controls legend {font-weight:650}
.controls .pick {flex:0 1 auto;font-weight:500}
.controls{gap:.4rem}
.controls label:first-child {flex:0 1 auto}
.list{counter-reset:items;display:flex;flex-direction:column}
.list details{counter-increment:items;order:2}
.list .info{order:1;font-size:1.16rem;margin:1rem 0}
.list .info b::after{content:counter(items);padding-inline:.5rem}
.board:has(input[value="blocked"]:checked) details[data-gate="pending"] {display:none}
@media print{.languages,.controls{display:none}}
"""
REPO = "https://github.com/TheHalfmoon/Flowstack/"
PHASES = {
    "discover": ("Discovery", "التعرّف"), "account": ("Account", "الحساب"),
    "research": ("Research", "البحث"), "team": ("Team and AI", "الفريق والمساعد"),
    "billing": ("Billing and exit", "الفوترة والمغادرة"),
}
TYPES = {
    "render": ("Page rendered", "عُرضت الصفحة"), "sample": ("Public sample", "عينة عامة"),
    "tested": ("Isolated test", "اختبار معزول"), "partial": ("Partial", "جزئي"),
    "fixture": ("Offline fixture", "محاكاة محلية"),
}
LABELS = {
    **TYPES, "pending": ("Review pending", "بانتظار المراجعة"),
    "blocked": ("Blocked", "متوقّف"), "open": ("Unverified", "غير متحقق"),
}


def section(rows, ar):
    language = "ar" if ar else "en"
    direction = "rtl" if ar else "ltr"
    key = "arabic" if ar else "english"
    sha = rows[0]["source_sha"]
    blocked = sum(r["commercial_status"] == "blocked" for r in rows)

    def t(en, arabic):
        return arabic if ar else en

    def label(code):
        return t(*LABELS[code])

    def filters(field, options, title):
        buttons = []
        for name, text in {"all": ("All", "الكل"), **options}.items():
            checked = " checked" if name == "all" else ""
            buttons.append(f'<label class="pick"><input type="radio" name="{field}" value="{name}"{checked}>{t(*text)}</label>')
        return f'<fieldset><legend>{title}</legend>{"".join(buttons)}</fieldset>'

    def entry(row):
        def value(field):
            return escape(row[field + "_" + language])

        phase, tech, gate = row["phase"], row["technical_status"], row["commercial_status"]
        sources = " ".join(f'<a dir="ltr" href="{REPO}blob/{sha}/{ref}">{ref}</a>'
                           for ref in row["sources"].split("|"))
        return f"""<details data-phase="{phase}" data-technical="{tech}" data-gate="{gate}">
<summary><bdi class="code">{row['id']}</bdi><strong>{value('journey')}</strong>
<span class="pill {tech}">{label(tech)}</span><span class="pill {gate}">{label(gate)}</span></summary>
<div class="panel"><div class="evidence">
<div><h3>{t("Current evidence", "الأدلة الحالية")}</h3><p>{value("evidence")}</p></div>
<div><h3>{t("Next acceptance check", "الفحص التالي للاعتماد")}</h3><p>{value("gate")}</p></div></div>
<div class="labels"><span>{t("English", "الإنجليزية")} · {label(row["english_check"])}</span>
<span>{t("Arabic", "العربية")} · {label(row["arabic_check"])}</span></div>
<div class="labels sources"><strong>{t("Sources", "المصادر")}</strong>{sources}</div></div></details>"""

    return f"""<section class="board {key}" lang="{language}" dir="{direction}">
<div class="hero"><div>
<p class="flag">{t("V3  /  RELEASE ON HOLD  ·  30 DEC 2026", "الإصدار الثالث  /  الإطلاق معلّق  ·  30 ديسمبر 2026")}</p>
<h1>{t("Customer journey review", "مراجعة رحلة العميل")}</h1>
<p>{t("Django and the official Python MCP client ran in memory. Public reads covered article attention and company suggestions. Commercial social access, official sandbox checkout and named AI clients remain unverified.", "اختُبر التطبيق وعميل بايثون الرسمي في الذاكرة. شملت القراءات العامة الاهتمام بالمقالات واقتراحات الشركات. لم نتحقق بعد من المصادر الاجتماعية التجارية والدفع التجريبي الرسمي والاتصال بتطبيق مساعد محدّد.")}</p>
</div><div class="metric"><strong dir="ltr">0 / {len(rows)}</strong>
<p>{t("Journeys commercially qualified", "رحلات معتمدة تجاريًا")}</p>
<small>{blocked} {t("blocked", "متوقّفة")} · {len(rows)-blocked} {t("pending review", "بانتظار المراجعة")}</small></div></div>
<form class="controls">
{filters("phase", PHASES, t("Journey phase", "مرحلة الرحلة"))}
{filters("technical", TYPES, t("Technical evidence", "الدليل التقني"))}
<label class="pick"><input type="checkbox" name="gate" value="blocked">{t("Show blockers only", "اعرض المتوقّف فقط")}</label>
<button type="reset">{t("Reset filters", "إعادة ضبط المرشحات")}</button>
<a href="../acceptance.csv">{t("Bilingual CSV", "ملف البيانات باللغتين")}</a>
</form>
<p class="note">{t("Open a journey to see sources and the next check. Language labels describe the sample or page tested. Neither language has completed full customer acceptance. Reset filters if no rows match.", "افتح الرحلة لعرض الأدلة والفحص التالي. يصف تقييم اللغة العينة أو الصفحة المختبرة. لم تُعتمد الرحلة الكاملة بأي من اللغتين. أعد ضبط المرشحات إن غابت النتائج.")}</p>
<div class="list">{"".join(entry(r) for r in rows)}
<h2 class="info">{t("Matching journeys", "الرحلات المطابقة")}<b></b></h2></div>
<footer><div class="labels">
<a href="{REPO}tree/{sha}">{t("Reviewed revision", "الإصدار المراجَع")} · <bdi>{sha[:12]}</bdi></a>
<a href="{REPO}blob/{sha}/docs/evidence/matrix/current.csv">{t("Separate V2 matrix · 83 components", "مصفوفة الإصدار الثاني · 83 مكوّنًا")}</a>
</div></footer></section>"""


def render(rows):
    rules = "".join(
        f'.board:has(input[name="{field}"][value="{value}"]:checked) details:not([data-{field}="{value}"])'
        + "{display:none}\n"
        for field, choices in (("phase", PHASES), ("technical", TYPES)) for value in choices)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>Flowstack · Customer journey review · مراجعة رحلة العميل</title>
<style>{CSS}{rules}</style></head><body>
<header class="wrap"><div class="brand" dir="ltr">
<svg aria-hidden="true" viewBox="0 0 36 36" width="33" height="33" fill="currentColor"><path d="M3 8 15 2h18l-12 6H3zm0 4h18l12-6v7l-12 6H3zm0 11h10l9-4v7l-9 5H3z"/></svg>Flowstack</div>
<div class="languages">
<label class="locale"><input id="english" type="radio" name="lang" checked>English</label>
<label class="locale" lang="ar"><input id="arabic" type="radio" name="lang">العربية</label>
</div></header>
<main class="wrap">{section(rows, False)}{section(rows, True)}</main>
</body></html>
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="refresh dashboard after editing the CSV")
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    result = sync((here.parent / "acceptance.csv").read_text(encoding="utf8"), here.parents[3])
    target = here / "index.html"
    if args.write:
        target.write_text(result, encoding="utf8")
    else:
        require(target.read_text(encoding="utf8") == result, "Review the CSV and rebuild with --write")
    print("20 bilingual journeys checked")
