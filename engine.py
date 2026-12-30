"""Offline collection model, transparent scoring and local operations."""
from __future__ import annotations
import collections as co
import datetime as dt
import itertools,json,math,re,sqlite3,statistics as st,unicodedata,uuid
from pathlib import Path
from contextlib import closing
from urllib.parse import urlsplit
from sample import demo

HERE=Path(__file__).resolve().parent
TOOLS=json.loads((HERE/"docs/flowstack/deep-rea/mcp-contracts.json").read_text(encoding="utf8"))["tools"]
TOOLS.append(dict(name="sprint",description="Draft an evidence-led shoot plan locally.",inputSchema={
 "type":"object","additionalProperties":False,"required":["product"],"properties":{
 "product":{"type":"string","minLength":1,"maxLength":60},"language":{"type":"string","enum":["en","ar"]},
 "budget":{"type":"number","minimum":0,"maximum":10000000},"brand":{"type":"string","minLength":1}}},outputSchema=TOOLS[0]["outputSchema"]))
from operations import catalog,ALIASES,SCENARIOS,PAGED,WRITES
TOOLS=catalog(TOOLS)
SCHEMAS={x["name"]:x["inputSchema"] for x in TOOLS}
MAX_BYTES=4194304
class Conflict(ValueError):pass
def require(ok,reason):
    if not ok:raise ValueError(reason)

def short(s,limit=256,empty=False):
    return isinstance(s,str) and len(s)<=limit and (empty or bool(s.strip())) and "\0" not in s and not re.search(r"[\ud800-\udfff]",s)

def day(v):
    require(isinstance(v,str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",v),"Use YYYY-MM-DD")
    return dt.date.fromisoformat(v).toordinal()

def encode(x):
    return json.dumps(x,ensure_ascii=False,separators=(",",":"),allow_nan=False)

def validate(data):
    require(isinstance(data,dict) and set(data)<={"rows","settings","demo"},"Expected rows, optional settings and demo")
    rows=data.get("rows")
    require(isinstance(rows,list) and len(rows)<=5000,"Maximum 5,000 rows in an array")
    require(len(encode(rows).encode())<=MAX_BYTES,"Collection exceeds 4 MiB")
    required=set("id brand account platform date kind views topic format hook source".split())
    seen=set();density=co.Counter()
    for n,x in enumerate(rows,1):
        prefix=f"Row {n} · "
        require(isinstance(x,dict) and required<=x.keys() and set(x)<=required|{"last_seen","comments","review","visual"},prefix+"Invalid fields")
        for key in required-{"views"}:
            require(short(x[key],2048 if key in ("hook","source") else 128),prefix+key)
        require(x["id"] not in seen,prefix+"Duplicate ID")
        seen.add(x["id"])
        cohort=tuple(x[f] for f in ("brand","platform","account","date","kind"))
        density[cohort]+=1
        require(density[cohort]<=32,prefix+"Limit 32 records per account, kind and day")
        require(x["kind"] in ("video","ad","carousel","image"),prefix+"Unknown kind")
        require(type(x["views"]) is int and 0<=x["views"]<=2**53-1,prefix+"Invalid views")
        require(day(x.get("last_seen",x["date"]))>=day(x["date"]),prefix+"Reversed interval")
        url=urlsplit(x["source"])
        require(url.scheme=="https" and url.hostname and url.port!=0 and "@" not in url.netloc and not re.search(r"[\s\\]",x["source"]),prefix+"Use a plain HTTPS source")
        require(all(short(x.get(k,""),2000,True) for k in ("visual","review")),prefix+"Invalid annotation")
        comments=x.get("comments",[])
        require(isinstance(comments,list) and len(comments)<=100 and all(short(s,2000) for s in comments),prefix+"Invalid comments")
    s={"watch":[],"memory":{},"outcomes":{},"feedback":[],"records":{},"log":[]}
    incoming=data.get("settings",{})
    require(isinstance(incoming,dict) and set(incoming)<=s.keys()|{"watch_limit"},"Invalid settings")
    s.update(incoming)
    for k,v in s.items():
        if k=="watch_limit":
            require(type(v) is int and 1<=v<=500,"Watch limit must be between 1 and 500")
            continue
        if k=="log":
            require(isinstance(v,list) and len(v)<=2000,"Invalid decision log")
            for item in v:
                require(isinstance(item,dict) and set(item)=={"date","format","revision","status"} and
                        type(item["revision"]) is int and item["revision"]>0 and day(item["date"]) and
                        short(item["format"],2000) and short(item["status"],2000),"Invalid decision event")
            continue
        if k=="records":
            from research import validate_records
            validate_records(v)
            continue
        is_map=k in ("memory","outcomes")
        require(isinstance(v,dict if is_map else list) and len(v)<=500 and all(short(a,2000) for a in v),f"Invalid {k}")
        if is_map:require(all(short(text,2000) for text in v.values()),"Invalid values")
    require(len(encode(s).encode())<=524288,"Settings exceed 512 KiB")
    require(type(data.get("demo",False)) is bool,"Invalid demo flag")
    s["watch"]=sorted(set(s["watch"]))
    require(len(s["watch"])<=s.get("watch_limit",500),"Watch limit reached")
    return dict(rows=rows,settings=s,demo=data.get("demo",False) or any(urlsplit(x['source']).hostname.endswith(".example") for x in rows))

def norm(s):
    s=unicodedata.normalize("NFKD",s.casefold().strip()).replace("ـ","")
    return "".join(c for c in s if unicodedata.category(c)!="Mn").replace("ى","ي")
def match(text,q):return norm(q) in norm(text)
def tokens(s):return set(re.findall(r"\w+",norm(s)))
def relevance(s,q):
    w=tokens(q)
    return len(tokens(s)&w)/len(w) if w else 0
def question(s):
    return bool(re.search(r"[?؟]|\b(how|when|what|can|why|where|هل|كيف|متي|كم|لماذا|اين)\b",norm(s)))
def label(s):
    t=norm(s)
    if re.search(r"expensive|too much|cannot|can't|won't|don't want|do not want|worried|غالي|اخاف|صعب|لا اريد|ما ابي",t):return "objection"
    if re.search(r"\b(price|cost|buy|order|purchase|available|stock|shipping)\b|سعر|اشتري|اطلب|متوفر|بكم",t):return "purchase"
    return "question" if question(s) else "other"
def ranked(x):
    return (x["lift"] is None,-(x["lift"] or 0),-(x["views"] or 0),x["id"])
def enrich(rows):
    history=co.defaultdict(lambda:co.deque(maxlen=12))
    bydate=sorted(rows,key=lambda r:(r["date"],r["id"]))
    output=[]
    for date,group in itertools.groupby(bydate,key=lambda r:r["date"]):
        today=co.defaultdict(list)
        for r in group:
            k=tuple(r[f] for f in ("brand","account","platform","kind"))
            past=history[k]
            from ledger import exact_median_twice
            q=exact_median_twice(v[0] for v in past) if len(past)>=3 else None
            baseline=q/4 if q is not None else None
            peers=[i for _,ids in past for i in ids]
            hook=r["hook"]
            family="question" if question(hook) else "number" if re.search(r"\d",hook) else "direct"
            signals=[dict(text=s,label=label(s),source="comment") for s in r.get("comments",[])]
            if r.get("review"):signals.append(dict(text=r["review"],label=label(r["review"]),source="review"))
            end=r.get("last_seen",date)
            output.append({"visual":"","comments":[],"review":"","last_seen":end,**r,"family":family,"baseline":baseline,"baseline_quarters":q,
                 "lift":round(r["views"]/baseline,4) if baseline else None,"peers":peers,"signals":signals,
                 "days":1+day(end)-day(date),"outlier":bool(q and r["views"]*4>=3*q)})
            today[k].append(r)
        for k,events in today.items():
            history[k].append((exact_median_twice(x["views"] for x in events),[x["id"] for x in events]))
    return sorted(output,key=ranked)
def groups(rows,fields):
    g=co.defaultdict(list)
    for r in rows:g[tuple(r[k] for k in fields)].append(r)
    return g
def ids(rows):return [r["id"] for r in rows]
def creators(rows):
    output=[]
    for (a,p),rs in groups(rows,["account","platform"]).items():
        unique={}
        for x in rs:
            for s in x["signals"]:
                if s["source"]!="comment":continue
                key=(x["id"]," ".join(norm(s["text"]).split()))
                if key[1]:unique[key]=unique.get(key,False) or s["label"]=="purchase"
        count=len(unique)
        purchases=sum(unique.values())
        output.append(dict(account=a,platform=p,comments=count,purchase=purchases,measure="comment_purchase_intent",confirmed_sales=None,
                 raw_comments=sum(len(x["comments"]) for x in rs),unit="distinct wording per post",
                 score=round((1+purchases)/(2+count),5) if count else None,ids=ids(rs)))
    return sorted(output,key=lambda x:(-(x["score"] or 0),x["account"],x["platform"]))
def trends(rows,end):
    eligible=[r for r in rows if 0<=end-day(r["date"])<14]
    def breadth(rs):return len({(r["platform"],r["account"]) for r in rs})
    active=breadth(r for r in eligible if end-day(r["date"])<7)
    result=[]
    for (topic,),rs in groups(eligible,["topic"]).items():
        recent=[r for r in rs if end-day(r["date"])<7]
        c=len(recent);p=len(rs)-c;a=breadth(recent)
        result.append(dict(topic=topic,current=c,prior=p,breadth=a,saturation=round(a/active,4) if active else None,
          score=round(math.log2((1+c)/(1+p))*math.log2(1+a),4),ids=ids(rs)))
    return sorted(result,key=lambda x:(-x["score"],x["topic"]))
def patterns(rows):
    result=[]
    for (fmt,),rs in groups(rows,["format"]).items():
        result.append(dict(format=fmt,count=len(rs),breadth=len(groups(rs,["platform","account"])),
                  families=dict(co.Counter(x["family"] for x in rs)),ids=ids(rs)))
    return sorted(result,key=lambda x:(-x["breadth"],-x["count"],x["format"]))

def state(doc,rev,identity,projection=None):
    rs=enrich(doc['rows']) if projection is None else projection; prefs=doc["settings"]
    cutoff=max((x["last_seen"] for x in rs),default=None)
    end=day(cutoff) if cutoff else 0
    audience=prefs["memory"].get("audience","")
    chosen=[]
    for x in rs:
        if prefs["watch"] and x["brand"] not in prefs["watch"]:continue
        if x["lift"] is None or end-day(x["date"])>=7:continue
        score=relevance(" ".join(x[k] for k in ("hook","topic","format","brand")),audience)
        tried=x["format"] in prefs["outcomes"]
        chosen.append(dict(id=x["id"],brand=x["brand"],hook=x["hook"],lift=x["lift"],relevance=score,tested=tried,
            reason=f'{x["lift"]:.2f}× · {len(x["peers"])} prior records · {x["format"]}',
            action="Change only the opening. Hold the audience and format fixed.",peers=x["peers"]))
    chosen.sort(key=lambda x:(x["tested"],-x["relevance"],-x["lift"],x["id"]))
    return dict(revision=rev,collection=identity,rows=rs,settings=prefs,demo=doc["demo"],as_of=cutoff or "unknown",
                creators=creators(rs),trends=trends(rs,end),briefing=chosen[:5])

def check(name,args):
    require(isinstance(name,str) and name in SCHEMAS,"Unknown operation")
    spec=SCHEMAS[name];props=spec["properties"]
    require(isinstance(args,dict) and set(args)<=props.keys() and set(spec.get("required",[]))<=args.keys(),"Check required and unknown arguments")
    for k,v in args.items():
        field=props[k];kind=field["type"]
        if kind=="string":require(short(v,field.get("maxLength",2048 if k=="hook" else 2000)),f"Invalid {k}")
        elif kind=="boolean":require(type(v) is bool,"Expected boolean")
        elif kind=="array":require(isinstance(v,list) and 1<=len(v)<=5 and all(short(z) for z in v) and len(set(v))==len(v),"Use 1–5 distinct brands")
        else:require((type(v) is int or kind=="number" and type(v) is float) and field.get("minimum",0)<=v<=field.get("maximum",10**9),"Invalid number")
        if "enum" in field:require(v in field["enum"],f"Unknown {k}")
    name=ALIASES.get(name,name)
    if name=="watch" and args["action"]!="list":require("brand" in args,"Choose a brand")
    if name=="memory" and args["action"]=="delete":require("key" in args,"Choose one memory key")
    if name=="memory" and args["action"]=="save":require("key" in args and "value" in args,"Specify key and value")

def mutates(name,a):
    name=ALIASES.get(name,name)
    return name in WRITES-{"watch","memory"} or name=="memory" and a.get("action") in ("save","delete") or name=="watch" and a.get("action") in ("add","remove")
def operate(view,name,a):
    check(name,a);s=view["settings"];rs=view["rows"]
    name=ALIASES.get(name,name)
    if name in SCENARIOS:
        from scenarios import run
        return run(view,name,a)
    from research import definitions
    if name in definitions:
        from research import run
        return run(view,name,a)
    for k in ("topic","platform","brand","visual_setup"):
        if k in a and name!="sprint":
            field="visual" if k=="visual_setup" else k
            rs=[x for x in rs if (match(x[field],a[k]) if k in ("topic","visual_setup") else norm(x[field])==norm(a[k]))]
    evidence=[]
    if name in ("research","leaders","patterns","openers"):
        entity=a.get("entity",{"patterns":"formats","openers":"hooks"}.get(name,"posts"))
        require("min_ad_days" not in a or entity=="ads","Use min_ad_days only for ads")
        if entity=="ads":rs=sorted([x for x in rs if x["kind"]=="ad" and x["days"]>=a.get("min_ad_days",0)],key=lambda x:(-x["days"],-(x["views"] or 0),x["id"]))
        if entity=="posts":rs=[x for x in rs if x["kind"]!="ad"]
        if name=="leaders":rs=[x for x in rs if x["outlier"]]
        items=patterns(rs) if entity=="formats" else ([{k:x[k] for k in ("id","hook","family","source","lift","baseline")} for x in rs] if entity=="hooks" else rs)
    elif name=="get_evidence":
        hit=view.get("_archive",{}).get(a["id"])
        items=[hit] if hit else [r for r in rs if r["id"]==a["id"]]
    elif name in ("post","format","hook"):
        k="id" if name=="post" else name
        items=[x for x in rs if x[k]==a.get("post_id",a.get(name))]
    elif name in ("companies","compare","snapshot"):
        items=[]
        for (brand,),xs in groups(rs,["brand"]).items():
            if name=="compare" and brand not in a["brands"]:continue
            items.append(dict(brand=brand,posts=len(xs),accounts=len(groups(xs,["platform","account"])),ads=sum(x["kind"]=="ad" for x in xs),ids=ids(xs)))
        items.sort(key=lambda x:(-x["posts"],x["brand"]))
    elif name=="audience":items=[dict(id=x["id"],brand=x["brand"],**z) for x in rs for z in x["signals"]]
    elif name=="creators":items=creators(rs)
    elif name=="briefing":items=view["briefing"]
    elif name=="changes":
        start=day(a["since"]) if a.get("since") else 0
        items=[{"id":x["id"],"last_seen":x["last_seen"],"brand":x["brand"],"kind":x["kind"]} for x in rs if day(x["last_seen"])>start and (not s["watch"] or x["brand"] in s["watch"])]
        items.sort(key=lambda x:x["last_seen"],reverse=True)
    elif name=="watch":
        watch=set(s["watch"])
        if a["action"]=="add":
            require(a["brand"] in watch or len(watch)<s.get("watch_limit",500),"Watch limit reached")
            watch.add(a["brand"])
        elif a["action"]=="remove":watch.discard(a["brand"])
        s["watch"]=sorted(watch);items=[dict(brand=b) for b in s["watch"]]
    elif name=="memory":
        if a["action"]=="delete":s["memory"].pop(a["key"],None)
        if a["action"]=="save":s["memory"][a["key"]]=a["value"]
        items=[dict(key=k,value=v) for k,v in s["memory"].items() if "key" not in a or a["key"]==k]
    elif name=="outcome":
        s.setdefault("log",[]).append(dict(date=str(dt.datetime.now(dt.timezone.utc).date()),
                 revision=view["revision"]+1,format=a["format"],status=a["status"]))
        s["outcomes"][a["format"]]=a["status"]
        items=[dict(format=a["format"],status=a["status"])]
    elif name=="feedback":
        s["feedback"].append(a["message"]);items=[dict(saved=True,delivery="local")]
    elif name=="sprint":
        from creative import sprint
        draft=sprint(rs,**a)
        items=[draft];evidence=[b["source_id"] for b in draft["briefs"] if b["source_id"]]
    page={}
    if name in PAGED:
        start=a.get("offset",0);size=a.get("limit",50)
        total=len(items)
        items=items[start:start+size]
        if start or total>size:
            page["total"]=total
            if start+size<total:page["next_offset"]=start+size
    for item in items:
        if "id" in item:evidence.append(item["id"])
        evidence.extend(item.get("ids",[]));evidence.extend(item.get("peers",[]))
    return dict(items=items,as_of=view["as_of"],evidence=list(dict.fromkeys(evidence)),**page)


from storage import Store
