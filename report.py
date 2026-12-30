"""A portable, static weekly report. Requires no scripts, local database or network to read."""
from html import escape
from datetime import date,datetime,timezone,timedelta
from collections import Counter
def publication_window(view):
    if not view["rows"]:return [],[]
    end=date.fromisoformat(view["as_of"])
    watch=view["settings"]["watch"]
    today=[];prior=[]
    for x in view["rows"]:
        if watch and x["brand"] not in watch:continue
        age=(end-date.fromisoformat(x["date"])).days
        if 0<=age<7:today.append(x)
        if 7<=age<14:prior.append(x)
    return today,prior

def totals(view,t):
    now,before=publication_window(view)
    labels=[t("Brand","العلامة"),t("Last 7 days","آخر ٧ أيام"),t("Prior 7 days","الأيام السبعة السابقة"),t("Change","التغيّر")]
    cur,old=(Counter(x["brand"] for x in rs) for rs in (now,before))
    rows=[]
    for name in sorted(set(view["settings"]["watch"])|cur.keys()|old.keys()):
        change=f"{(cur[name]/old[name]-1):+.0%}" if cur[name] and old[name] else "—"
        rows.append([name,cur[name] or "—",old[name] or "—",change])
    return labels,rows

def render(view,lang="en"):
    if lang not in ("en","ar"):raise ValueError("Select en or ar")
    ar=lang=="ar"
    def t(en,arabic):return arabic if ar else en
    def txt(x):return "<bdi>"+escape(str(x))+"</bdi>"
    title=t("Weekly briefing","الموجز الأسبوعي")
    cutoff=view["as_of"]
    direction="rtl" if ar else "ltr"
    head=f'''<!doctype html><html lang="{lang}" dir="{direction}"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline'">
<title>Flowstack · {title}</title>
<style>
body{{margin:40px auto;max-width:890px;padding:0 22px;font:16px/1.55 'Segoe UI',Arial;color:#1c2042;overflow-wrap:anywhere}}
header{{border-top:5px solid #6049e6;padding:21px 0 12px;border-bottom:1px solid #d7d5ea}}
h1{{font-size:32px;line-height:1.2;margin:10px 0}}h2{{font-size:21px;color:#403597;margin-top:30px}}
small{{color:#535776}}article{{padding:16px 20px;border:1px solid #deddf0;border-radius:12px;margin:12px 0;break-inside:avoid}}
h3{{font:23px/1.36 Georgia,serif;margin:8px 0}}table{{width:100%;border-collapse:collapse}}td,th{{text-align:start;border-bottom:1px solid #deddf0;padding:10px 4px}}
summary{{cursor:pointer;color:#4938b7}}li{{padding:3px}}@media print{{body{{margin:0}}}}
</style><header><b>Flowstack</b> · {t("Fictional data","بيانات خيالية") if view["demo"] else t("Local collection","مجموعة محلية")}
<h1>{title}</h1><small>{t("Collection","المجموعة")} {txt(view["collection"])} · {t("Revision","الإصدار")} {view["revision"]} · {t("Exported","تاريخ التصدير")} {txt(datetime.now(timezone.utc).isoformat(timespec="seconds"))}</small></header>'''
    if not view["rows"]:return head+"<p>"+t("No data in this collection.","لا توجد بيانات في هذه المجموعة.")+"</p></html>"
    end=date.fromisoformat(cutoff)
    watch=view["settings"]["watch"]
    records={**view.get("_archive",{}),**{x["id"]:x for x in view["rows"]}}
    today,prior=publication_window(view)
    body=[head,f'<h2>{txt(date.fromordinal(max(1,end.toordinal()-6)))} — {txt(end)}</h2>',
        '<p>'+t("Watch scope","نطاق الرصد")+' · '+(', '.join(map(txt,watch)) if watch else t("All imported brands. Follow a brand to narrow this report.","كل العلامات المستوردة. تابع علامة لتخصيص الموجز."))+'</p>',
        '<p>'+t("Counts reflect imported publication dates only. A missing observation does not prove inactivity. No live refresh or sales data.","تعتمد الأعداد على تواريخ النشر المستوردة فقط. غياب السجل لا يثبت توقف النشاط. لا توجد بيانات مبيعات أو تحديث مباشر.")+'</p>']
    labels,summary=totals(view,t)
    body.append("<table><tr>"+"".join(f"<th>{x}</th>" for x in labels)+"</tr>")
    for row in summary:
        body.append("<tr>"+"".join(f"<td>{txt(k)}</td>" for k in row)+"</tr>")
    body.append("</table><small>"+t("A dash means the sample is missing or the comparison is undefined.","تشير الشرطة إلى غياب العينة أو تعذر المقارنة.")+"</small>")
    def cite(x):
        return "<li>"+" · ".join(txt(x[k]) for k in ("id","brand","platform","account","kind","date","views","source"))+"</li>"
    body.append("<h2>"+t("What to test","ما الذي نختبره؟")+"</h2>")
    if not view["briefing"]:
        body.append(t("No comparable records in this window.","لا توجد سجلات قابلة للمقارنة في هذه الفترة."))
    for b in view["briefing"]:
        x=records[b["id"]]
        body.append(f'<article><b>{txt(x["brand"])} · {txt(x["format"])}</b><h3>{txt(x["hook"])}</h3>'
          +txt(f'{x["views"]:,} ÷ {x["baseline"]:,} = {x["lift"]:.2f}×')+' · '+t("views versus the median of prior daily medians","المشاهدات مقارنة بوسيط القيم اليومية السابقة")
          +'<p>'+t("Test a second opening with the same format and audience.","اختبر افتتاحية أخرى مع تثبيت القالب والجمهور.")+'</p>'
          +'<details><summary>'+t("Source and comparison records","المصدر وسجلات المقارنة")+'</summary><ul>'+cite(x)+''.join(cite(records[k]) for k in x["peers"])+'</ul></details></article>')
    body.append('<details><summary>'+t("Publication counts and sources","أعداد المنشورات ومصادرها")+'</summary><ul>'+''.join(cite(x) for x in today+prior)+'</ul></details></html>')
    return "".join(body)

if __name__=="__main__":
    from pathlib import Path
    from engine import Store
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",required=True);p.add_argument("--out",required=True);p.add_argument("--language",choices=["en","ar"],default="en")
    args=p.parse_args()
    if not Path(args.db).is_file():p.error("Select an existing Flowstack database")
    store=Store(args.db)
    result=render(store.request("report",store.request("token")),args.language)
    with open(args.out,"x",encoding="utf8") as file:file.write(result)
