"""Evidence-bound market, creator and campaign operations."""
from collections import Counter,defaultdict
from statistics import median
import datetime as dt
import hashlib,json,os,re
from pathlib import Path
from operations import string,enum,LANG,DAY,PAGED
from ledger import require,plain,digest

ID=string()
NUM=dict(type="integer",minimum=0,maximum=2**53-1)
POS=dict(type="integer",minimum=1,maximum=1000000)
SCOPE=dict(brand=ID,platform=ID,topic=ID)
BRIEF=dict(brand=ID,language=LANG,product=string(60),as_of=DAY)
definitions={}
def add(name,desc,fields,must="",paged=False):
    definitions[name]=(desc,fields,must.split())
    if paged:PAGED.add(name)

add("save_brand","Save a brand profile and target audience",dict(brand=ID,product=ID,audience=string(500),voice=string(500),website=string(500),handle=ID,draft_brand=ID),"brand product audience")
add("profiles","List local brand profiles",dict(brand=ID))
add("bookmark","Save one observation",dict(id=ID,note=string(500)),"id")
add("remove_bookmark","Remove a saved observation",dict(id=ID),"id")
add("saved","Saved observations and notes",{},"",True)
add("market","Find matches across evidence, accounts, URLs and customer words",
    {**SCOPE,"q":string(500),"offer":string(2048),"metric":enum("views","likes"),"kind":enum("ad","video","text","image","carousel"),"since":DAY,"through":DAY,
     "sort":enum("lift","views","date","velocity","days"),"minimum_lift":{"type":"number","minimum":0,"maximum":100000}},"",True)
add("index","Rank categories, companies, products, hooks and formats",dict(**SCOPE,min_accounts=POS,group=enum("offer","topic","brand","format","family","product","platform","account","month","hour","kind")),"group",True)
from discovery import MODES
add("explore","Explore stable IDs, sources, formats, hooks, hours, daily metrics and 30-day view totals",
    dict(mode=enum(*MODES),brand_id=ID,account=ID,platform=ID,topic=ID,as_of=DAY,
         zone=enum("UTC","America/New_York","Asia/Riyadh")),"mode",True)
add("watch_limit","Set this profile's local watch capacity. Existing targets cannot be evicted.",
    dict(limit=dict(type="integer",minimum=1,maximum=500)),"limit")
add("public_lookup","Explore four capped fictional public examples without using the profile as a source",
    dict(method=enum("get_whats_working","get_working_formats","get_brand_snapshot","get_hook_examples"),
         brand=ID,niche=ID,platform=ID,query=ID,type=ID,limit=POS),"method")
add("research_ads","Compare a single ad provider with dated status evidence and failed scans",
    dict(provider=enum("google","meta"),language=LANG,brand=ID,account=ID,q=string(500),as_of=DAY,
         failed_scans=dict(type="array",items=DAY,minItems=1,maxItems=5,uniqueItems=True)),"provider",True)
add("review_delivery","Preview an offline delivery exercise. Use JSON action preview, view or status",dict(command=string(8000)),"command")
add("simulate_delivery","Record an explicitly approved simulation locally, with no external delivery",dict(command=string(8000)),"command")
add("archive_month","Seal a profile-wide monthly report or return the identical edition",dict(month=string(7),language=LANG),"month")
add("report_editions","List archived months or open an immutable citation",dict(month=string(7),citation=ID,language=LANG),"",True)
add("watch_alerts","Acknowledge up to 100 new local watch matches once",{})
add("history","Compare equal adjacent periods of published posts",dict(**SCOPE,niche=ID,format=ID,through=DAY,days=dict(type="integer",minimum=1,maximum=365)),"through")
add("timeline","Chronological observations for an example",dict(id=ID),"id",True)
add("discover_competitors","Order brands by topic overlap",dict(brand=ID),"brand",True)
add("compare_competitors","Compare scale and prior-relative views",dict(brands=dict(type="array",items=ID,minItems=1,maxItems=5,uniqueItems=True)),"brands")
add("creator_fit","Compare creator relevance and observed buying questions",dict(**SCOPE,query=string(256)),"query",True)
add("analyze_comments","Group typed comments and reviews with exact quotes",dict(**SCOPE,id=ID,language=LANG),"",True)
add("detect_trends","Compare recent and prior topic activity",SCOPE,"",True)
add("analyze_ad","Inspect an ad and compare related creative",dict(id=ID),"id")
add("explain_recommendation","Reconstruct a baseline and identify counterexamples",dict(id=ID),"id")
add("breakdown","Separate the opening, text structure, action and available visual evidence",dict(id=ID,language=LANG),"id")
add("analyze_video","Read operator-attached local media analysis by observation",dict(id=ID,shot=POS,revision=POS),"id")
for name in ["generate_creative_brief","generate_content_calendar","generate_campaign"]:
    add(name,"Generate a local, evidence-linked creative plan",BRIEF,"product")
add("record_test","Store one variant’s controlled test result",dict(id=ID,campaign=ID,variant=ID,hypothesis=string(500),metric=ID,successes=NUM,trials=POS,date=DAY),
    "id campaign variant hypothesis metric successes trials date")
add("get_campaign_results","Retrieve observed test outcomes",dict(campaign=ID),"",True)
add("compare_campaigns","Compare weighted rates per metric and variant",dict(campaign=ID),"",True)
add("save_template","Save an editable opening with named slots",dict(title=ID,pattern=string(1000)),"title pattern")
add("fill_template","Render a complete local opening",dict(title=ID,product=ID,audience=ID,topic=ID),"title")
add("save_deck","Save a locally editable text carousel",dict(title=ID,slides=string(2000),id=ID,direction=enum("rtl","ltr")),"id title slides")
add("decks","List saved slide decks with attribution",{})
add("export_report","Produce a weekly report in Markdown or HTML",dict(language=LANG,format=enum("markdown","html"),only_brand=ID))
add("create_postral_draft","Prepare a pending proposal for operator transfer",dict(id=ID,postral_brand=string(100),account=enum("x","threads"),body=string(2000)),"id postral_brand account body")

def slots(pattern):
    names=re.findall(r"\{\{(product|audience|topic)\}\}",pattern)
    rest=re.sub(r"\{\{(product|audience|topic)\}\}","",pattern)
    require(names and "{" not in rest and "}" not in rest,"Use {{product}}, {{audience}} or {{topic}}")
    return sorted(set(names))

def text_spans(text):
    # Exact Unicode scalar offsets into the original text. No automatic truth judgment.
    spans=[]
    for hit in re.finditer(r"[^\n\r.!?؟]+[.!?؟]*|[.!?؟]+",text):
        piece=hit.group().strip()
        if piece:
            start=hit.start()+len(hit.group())-len(hit.group().lstrip())
            spans.append(dict(start=start,end=start+len(piece),text=piece))
    return spans

def validate_records(records):
    from engine import check,day
    require(isinstance(records,dict) and len(records)<=500,"Invalid records")
    for key,row in records.items():
        require(isinstance(row,dict) and isinstance(key,str),"Invalid record")
        name=key.split("/",1)[0]
        require(name in ("save_brand","bookmark","save_deck","record_test","save_template"),"Invalid record type")
        check(name,row)
        require(key==record_key(name,row),"Invalid record identity")
        if name=="record_test":
            day(row["date"]);require(row["successes"]<=row["trials"],"Successes exceed trials")
        if name=="save_template":slots(row["pattern"])
        if name=="save_deck":require(2<=len([s for s in row["slides"].splitlines() if s.strip()])<=12,"Use 2 to 12 nonempty slides")
        if name=="save_brand" and "website" in row:
            from urllib.parse import urlsplit
            host=urlsplit(row["website"])
            require(host.scheme=="https" and host.hostname and "@" not in host.netloc,"Use an HTTPS website")
def record_key(name,row):
    keys={"save_brand":["brand"],"bookmark":["id"],"save_deck":["title"],"save_template":["title"],"record_test":["campaign","metric","variant","date","id"]}
    return name+"/"+digest([row[k] for k in keys[name]])

def summary(rows):
    v=[r["views"] for r in rows if r["views"] is not None]
    lifts=[r["lift"] for r in rows if r["lift"] is not None]
    return dict(count=len(rows),measured=len(v),median_views=median(v) if v else None,scored=len(lifts),
                median_lift=median(lifts) if lifts else None,outliers=sum(r["outlier"] for r in rows),
                ids=[r["id"] for r in rows])

def sources(rows):
    return [dict(id=x["id"],account=x["account"],platform=x["platform"],source=x["source"],
                 date=x["date"],published_at=x.get("published_at"),observed_at=x.get("observed_at"),
                 date_basis="published" if x.get("published_at") else "first_seen" if x.get("raw_id") else "legacy")
            for x in rows]

def measure(x,metric,find):
    from ledger import exact_median_twice
    if metric=="views":
        return x["views"],x.get("baseline_quarters"),x["peers"]
    # Likes are compared only within the same carousel cohort and at the same age.
    # Unknown counts never become zero. Retain every contributing observation ID.
    if x["kind"]!="carousel":return None,None,[]
    by_day=defaultdict(list)
    refs=[]
    for ref in x["peers"]:
        row=find(ref)
        if row is not None and row.get("likes") is not None:
            by_day[row["date"]].append(row["likes"])
            refs.append(ref)
    denom=exact_median_twice(exact_median_twice(g) for g in by_day.values()) if len(by_day)>=3 else None
    return x.get("likes"),denom,refs

def run(view,name,a):
    from engine import day,match,norm,groups,creators,relevance,trends,ids
    from scenarios import run as scenario
    from ledger import decode
    from report import render
    rows=view["rows"]; archive=view.get("_archive",{})
    prefs=view["settings"]["records"]
    def saved(op):return [v for k,v in sorted(prefs.items()) if k.startswith(op+"/")]
    def find(i):
        return archive.get(i) or next((r for r in rows if r["id"]==i),None)
    r=find(a["id"]) if "id" in a else None
    if "id" in a and name!="remove_bookmark":require(r is not None,"Evidence unavailable")
    for k in ("platform","brand","topic"):
        if k in a and name not in ("discover_competitors","save_brand","profiles"):
            rows=[x for x in rows if match(x[k],a[k]) if k=="topic" or norm(x[k])==norm(a[k])]
    lang=a.get("language","en")
    tr=lambda en,ar:ar if lang=="ar" else en
    items=[];refs=[];meta={}
    if name in ("save_brand","bookmark","save_deck","record_test","save_template"):
        key=record_key(name,a)
        if name=="record_test":require(key not in prefs or prefs[key]==a,"Use a distinct test or date")
        if name=="save_brand":
            a=dict(a)
            original=a.pop("draft_brand",a["brand"])
            draft=view["settings"]["memory"].get("local.brandDraft")
            if draft:
                try:previous=json.loads(draft)
                except (ValueError,RecursionError):previous=None
                if isinstance(previous,dict) and previous.get("brand")==original:
                    view["settings"]["memory"].pop("local.brandDraft")
            if "handle" in a:require(re.fullmatch(r"@?[\w.-]+",a["handle"]),"Check handle")
        prefs[key]=dict(a);items=[a]
    elif name=="fill_template":
        template=prefs.get(record_key("save_template",a))
        require(template is not None,"Unknown template")
        body=template["pattern"]
        for key in slots(body):
            require(key in a and all(c not in a[key] for c in "{}"),"Unresolved variable "+key)
            body=body.replace("{{"+key+"}}",a[key])
        require("{" not in body and "}" not in body,"Unresolved template")
        items=[dict(title=a["title"],text=body)]
    elif name=="remove_bookmark":
        items=[dict(removed=prefs.pop(record_key("bookmark",a),None) is not None)]
    elif name in ("saved","profiles","decks","get_campaign_results"):
        for v in saved({"saved":"bookmark","profiles":"save_brand","decks":"save_deck","get_campaign_results":"record_test"}[name]):
            if any(k in a and v.get(k)!=a[k] for k in ("brand","campaign")):continue
            item=dict(v)
            if "id" in item:
                hit=find(item["id"])
                if not hit:continue
                item.update(hook=hit["hook"],source=hit["source"])
            items.append(item)
    elif name=="watch_limit":
        watches=view["settings"]["watch"]
        require(len(watches)<=a["limit"],"Remove targets before lowering the watch limit")
        view["settings"]["watch_limit"]=a["limit"]
        items=[dict(limit=a["limit"],used=len(watches))]
    elif name=="public_lookup":
        from provider_live import lookup
        reply=lookup(a["method"],{k:v for k,v in a.items() if k!="method"})
        return dict(items=[reply],evidence=[],as_of=reply["as_of"])
    elif name=="research_ads":
        from ad_research import analyze
        return analyze(archive.values() if archive else rows,a)
    elif name in ("archive_month","report_editions","watch_alerts","review_delivery","simulate_delivery"):
        import journal
        items=journal.execute(view,name,a)
    elif name=="explore":
        from discovery import explore
        items=explore(view,rows,a)
    elif name=="market":
        since=day(a.get("since","0001-01-01"));end=day(a.get("through","9999-12-31"))
        require(since<=end,"Reversed dates")
        metric=a.get("metric","views")
        from fractions import Fraction
        threshold=Fraction(str(a["minimum_lift"])) if "minimum_lift" in a else None
        if metric=="likes":require(a.get("kind","carousel")=="carousel","Likes require carousels")
        for x in rows:
            if "kind" in a and x["kind"]!=a["kind"]:continue
            if "offer" in a and x.get("offer")!=a["offer"]:continue
            if metric=="likes" and x["kind"]!="carousel":continue
            if not since<=day(x["date"])<=end:continue
            fields="brand account platform id raw_id format hook text caption topic visual source url review product offer".split()
            if "q" in a and not match(" ".join([str(x.get(k,"")) for k in fields]+x["comments"]),a["q"]):continue
            if threshold is not None or "metric" in a:
                value,denom,peers=measure(x,metric,find)
                scored=value is not None and bool(denom)
                if threshold is not None and (not scored or 4*value*threshold.denominator<denom*threshold.numerator):continue
                if "metric" in a:
                    x=dict(x,metric=metric,metric_value=value,metric_baseline=denom/4 if denom is not None else None,
                           metric_lift=round(4*value/denom,4) if scored else None,metric_peers=peers)
            items.append(x)
        key=a.get("sort","lift")
        if key=="lift" and "metric" in a:key="metric_lift"
        items.sort(key=lambda x:x["id"])
        items.sort(key=lambda x:(x.get(key) is not None,x.get(key)),reverse=True)
    elif name=="index":
        buckets=defaultdict(list)
        for x in rows:
            k=a["group"]
            v=x["date"][:7] if k=="month" else (x.get("published_at") or "")[11:13] if k=="hour" else x.get(k)
            buckets[v or "unknown"].append(x)
        items=[dict(value=v,accounts=len({(x["platform"],x["account"]) for x in g}),**summary(g)) for v,g in buckets.items()]
        if "min_accounts" in a:
            items=[x for x in items if x["accounts"]>=a["min_accounts"]]
            items.sort(key=lambda x:(-x["accounts"],-x["count"],x["value"]))
        else:items.sort(key=lambda x:(-x["count"],x["value"]))
        for i,item in enumerate(items,1):item["rank"]=i
    elif name=="history":
        end=day(a["through"]);span=a.get("days",7)
        require(end>=2*span,"Date range predates calendar")
        rows=[x for x in rows if ("niche" not in a or x["topic"]==a["niche"]) and ("format" not in a or x["format"]==a["format"])]
        for index in (0,1):
            window=[x for x in rows if index*span<=end-day(x["date"])<(index+1)*span and x["last_seen"]<=a["through"]]
            last=end-index*span
            dates=[str(dt.date.fromordinal(i)) for i in range(last-span+1,last+1)]
            observed=Counter(x["date"] for x in window)
            coverage=[dict(date=d,count=observed[d],coverage="partial" if observed[d] else "unknown") for d in dates]
            items.append(dict(period="current" if not index else "previous",days=span,start=dates[0],end=dates[-1],
                              accounts=len({(x["platform"],x["account"]) for x in window}),
                              formats=len({x["format"] for x in window}),coverage=coverage,**summary(window)))
    elif name=="timeline":
        group=[x for x in archive.values() if x["item_id"]==r.get("item_id")] or [r]
        items=sorted(group,key=lambda x:x.get("observed_at",x["date"]))
    elif name=="discover_competitors":
        base=[x for x in rows if x["brand"]==a["brand"]]
        topics={norm(x["topic"]) for x in base}
        for (b,),rs in groups(rows,["brand"]).items():
            common=topics & {norm(x["topic"]) for x in rs}
            if common and b!=a["brand"]:
                items.append(dict(brand=b,topics=sorted(common),ids=ids([x for x in rs+base if norm(x["topic"]) in common])))
        items.sort(key=lambda x:(-len(x["topics"]),x["brand"]))
    elif name=="compare_competitors":
        for b in a["brands"]:
            group=[x for x in rows if x["brand"]==b]
            items.append(dict(brand=b,posts=len(group),accounts=len({(x["platform"],x["account"]) for x in group}),
                              ads=sum(x["kind"]=="ad" for x in group),sources=sources(group),**summary(group)))
    elif name=="creator_fit":
        for (owner,p),g in groups(rows,["account","platform"]).items():
            x=creators(g)[0]
            x["relevance"]=round(sum(relevance(y["topic"]+" "+y["hook"],a["query"]) for y in g)/len(g),4)
            x["coverage"]=len(g);items.append(x)
        items.sort(key=lambda x:(-x["relevance"],-(x["score"] or 0),x["account"]))
    elif name=="analyze_comments":
        by=defaultdict(list)
        for x in rows:
            if r and x["id"]!=r["id"]:continue
            for s in x["signals"]:
                by[s["label"]].append(dict(id=x["id"],text=s["text"],source=s["source"]))
        for k,v in sorted(by.items()):
            unique={}
            for msg in v:
                unique.setdefault((msg["source"]," ".join(norm(msg["text"]).split())),msg)
            quotes=list(unique.values())[:20]
            reply={"purchase":tr("Which size or option are you looking for?","ما المقاس أو الخيار الذي تريده؟"),
                   "objection":tr("What would make this work better for you?","ما الذي قد يجعل هذا الخيار أنسب لك؟"),
                   "question":tr("Which detail would you like us to demonstrate?","أي تفصيل تريد أن نوضحه عمليًا؟")}.get(k,tr("Thank you for sharing your experience.","شكرًا لمشاركة تجربتك."))
            items.append(dict(label=k,count=len(unique),occurrences=len(v),quotes=quotes,
                              suggestions=[dict(quote_index=i,draft=reply) for i in range(len(quotes))],
                              ids=list(dict.fromkeys(msg["id"] for msg in v))))
    elif name=="detect_trends":
        items=trends(rows,day(view["as_of"])) if rows else []
        for x in items:
            x["direction"]="rising" if x["current"]>x["prior"] else "falling" if x["prior"]>x["current"] else "flat"
    elif name=="analyze_ad":
        require(r["kind"]=="ad","Choose an ad")
        variants=[x for x in rows if x["kind"]=="ad" and x["brand"]==r["brand"] and x["format"]==r["format"]]
        items=[dict(id=r["id"],start=r.get("published_at"),first=r.get("first_seen",r["date"]),last=r["last_seen"],
                    days=r["days"],active=r.get("active"),basis="start" if r.get("published_at") else "observed",
                    offer=r.get("offer"),cta=r.get("cta"),variants=[dict(id=x["id"],landing=x.get("landing"),hook=x["hook"]) for x in variants],
                    ids=ids(variants)+[r.get("first_id",r["id"])],profitability=None)]
    elif name=="explain_recommendation":
        counter=[x["id"] for x in rows if x["format"]==r["format"] and x["lift"] is not None and x["lift"]<1 and x["id"]!=r["id"]][:5]
        items=[dict(id=r["id"],observed_at=r.get("observed_at"),age_day=r.get("age_day"),prior_days=r.get("prior_days"),
                    views=r["views"],baseline=r["baseline"],lift=r["lift"],outlier=r["outlier"],threshold=3,
                    peers=r["peers"],counterexamples=counter,ids=counter)]
    elif name=="breakdown":
        text=r.get("text") or r.get("caption") or r["hook"]
        parts=[s.strip() for s in re.split(r"(?<=[؟.!?])\s+|\n+",text) if s.strip()]
        spans=text_spans(text)
        items=[dict(id=r["id"],opening=parts[0],body=parts[1:],spans=spans,offset_unit="unicode_codepoint",
                    text_field="text" if r.get("text") else "caption" if r.get("caption") else "hook",
                    visual=None if r["kind"]=="text" else r["visual"],audio=None if r["kind"]=="text" else r.get("audio"),
                    cta=r.get("cta"),family=r["family"],format=r["format"],
                    prompts=[tr("What changes when you try","ما الذي يتغيّر عندما تجرّب")+" "+r["topic"]+tr("?","؟"),
                             tr("See the difference in","شاهد الفرق في")+" "+r["topic"]])]
    elif name=="analyze_video":
        from transcript import resolve
        require(r["kind"]=="video","Choose a video")
        root=os.getenv("FLOWSTACK_MEDIA")
        require(root,"Set FLOWSTACK_MEDIA to a directory of reviewed media bundles")
        path=Path(root)/(hashlib.sha256(r["id"].encode()).hexdigest()+".json")
        require(path.is_file() and path.stat().st_size<10*1024*1024,"No attached analysis")
        bundle=decode(path.read_bytes())
        result=resolve(bundle,a.get("revision"),a.get("shot"))
        require(result["observation"]==r["id"],"Media belongs to another observation")
        from opening_player import opening_timeline
        full=resolve(bundle,a.get("revision")) if "shot" in a else result
        items=[dict(result,id=r["id"],opening_timeline=opening_timeline(full))]
    elif name.startswith("generate_"):
        result=scenario(view,"ideas",a)
        plan=result["items"][0]
        if name=="generate_content_calendar":return result
        plan["product"]=a["product"]
        plan["hypothesis"]=tr("Change only the opening and compare completion rates.","غيّر الافتتاحية فقط وقارن معدلات الإكمال.")
        plan["metric"]="completed_views / starts"
        if name=="generate_campaign":
            plan["variants"]=[dict(opening=c["opening"],test_day=c["shoot_on"]) for c in plan["concepts"][:2]]
        else:plan["concepts"]=plan["concepts"][:1]
        return result
    elif name=="compare_campaigns":
        tests=[x for x in saved("record_test") if "campaign" not in a or x["campaign"]==a["campaign"]]
        for (c,m,v),g in groups(tests,["campaign","metric","variant"]).items():
            trials=sum(x["trials"] for x in g);y=sum(x["successes"] for x in g)
            items.append(dict(campaign=c,metric=m,variant=v,successes=y,trials=trials,rate=round(y/trials,6),ids=ids(g)))
        items.sort(key=lambda x:(x["campaign"],x["metric"],-x["rate"],x["variant"]))
    elif name=="export_report":
        if "only_brand" in a:
            brand=a["only_brand"]
            watch=view["settings"]["watch"]
            require(not watch or brand in watch,"Brand outside watch scope")
            require(any(x["brand"]==brand for x in rows),"Unknown report brand")
            view=dict(view,settings=dict(view["settings"],watch=[brand]),
                      briefing=[x for x in view["briefing"] if x["brand"]==brand])
        for item in view["briefing"]:refs.extend([item["id"],*item["peers"]])
        from report import publication_window
        now,previous=publication_window(view)
        refs.extend(ids(now+previous))
        fmt=a.get("format","markdown")
        if fmt=="html":body=render(view,lang)
        else:
            import html
            def literal(v):return re.sub(r"([\\\x60*\[\]()#|!])",r"\\\1",html.escape(" ".join(str(v).split())))
            lines=["# "+tr("Weekly brief","موجز الأسبوع")+" · "+view["as_of"],""]
            if view["demo"]:lines.extend([tr("Fictional examples","أمثلة خيالية"),""])
            from report import totals
            labels,summary_rows=totals(view,tr)
            def table(row):return "| "+" | ".join(literal(col) for col in row)+" |"
            lines.extend([table(labels),"| --- | --- | --- | --- |",*map(table,summary_rows),"",
                tr("A dash means data or a valid comparison is missing.","الشرطة تعني غياب بيانات أو تعذر المقارنة."),""])
            for b in view["briefing"]:
                src=find(b["id"])
                lines.extend(["## "+literal(b["brand"])+" · "+str(b["lift"])+"×","",literal(b["hook"]),"",
                    literal(src.get("url",src["source"])),"",tr("Evidence","الدليل")+" · "+", ".join(literal(k) for k in [b["id"],*b["peers"]]),""])
            if not refs:lines.append(tr("No eligible examples","لا توجد أمثلة مؤهلة"))
            if refs:
                lines.extend(["## "+tr("Observation register","سجل المشاهدات"),""])
                for key in dict.fromkeys(refs):
                    x=find(key)
                    lines.append("- "+" · ".join(literal(x[k]) for k in ("id","brand","platform","account","kind","date","views","source")))
            body="\n".join(lines)
        items=[dict(format=fmt,body=body)]
    elif name=="create_postral_draft":
        from postral import make
        items=[make(a["postral_brand"],a["account"],a["body"],r)]
        refs.append(r["id"])
    if name in PAGED:
        start=a.get("offset",0);size=a.get("limit",50)
        meta["total"]=len(items)
        items=items[start:start+size]
        if start+size<meta["total"]:meta["next_offset"]=start+size
    for x in items:
        if "id" in x and name not in ("review_delivery","simulate_delivery"):refs.append(x["id"])
        refs.extend(x.get("ids",[]));refs.extend(x.get("peers",[]))
    return dict(items=items,evidence=list(dict.fromkeys(refs)),as_of=view["as_of"],**meta)
