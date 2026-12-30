"""Independent indexes on imported observations. Coverage is never assumed complete."""
import datetime as dt
import re
from collections import defaultdict
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from ledger import require

MODES=("companies","reach","official","categories","niches","formats","slideshows",
       "publishing_hours","hooks","momentum","daily_metrics")
RULES=(
 ("question",r"[?؟]|\b(?:why|what|where|هل|متى|لماذا|كم)\b"),
 ("tutorial",r"^(?:how to|طريقة|كيفية)\b"),
 ("warning",r"^(?:warning|avoid|تحذير|تجنب)\b"),
 ("contrast",r"\b(?:vs|versus|مقابل|أم)\b"),
 ("before_after",r"\b(?:before|قبل)\b.*\b(?:after|و?بعد)\b"),
 ("challenge",r"^(?:challenge|تحدي)\b"),
 ("number",r"^\d+"),
 ("story",r"^(?:my story|once|قصتي|ذات يوم)\b"),
 ("myth",r"^(?:myth|خرافة)\b"),
 ("offer",r"^(?:save|discount|خصم|وفر)\b"),
 ("experiment",r"^(?:i tested|i tried|جربت|اختبرت)\b"),
 ("command",r"^(?:stop|watch|try|شاهد|توقف|جرب)\b"),
 ("reveal",r"^(?:the secret|secret|سر|السر)\b"),
)

def classify(text):
    ar=bool(re.search(r"[ء-ي]",text))
    en=bool(re.search(r"[a-z]",text,re.I))
    language="mixed" if ar and en else "ar" if ar else "en" if en else "und"
    for rule,pattern in RULES:
        hit=re.search(pattern,text,re.I)
        if hit:return dict(rule=rule,language=language,matched=hit.group(),span=list(hit.span()))
    return dict(rule="unknown",language=language,matched=None,span=None)

def hour(stamp,zone):
    if not stamp:return "unknown"
    utc=dt.datetime.fromisoformat(stamp.replace("Z","+00:00"))
    try:
        local=utc.astimezone(ZoneInfo(zone))
    except ZoneInfoNotFoundError:
        # Default Windows Python has no IANA database. Restrict the fallback to
        # modern supported years and zones with an explicit transition rule.
        require(zone=="UTC" or 2007<=utc.year<=2026,"Install tzdata for this year")
        offset={"UTC":0,"Asia/Riyadh":3}.get(zone)
        if zone=="America/New_York":
            def sunday(month,day,h):
                d=dt.datetime(utc.year,month,day,h,tzinfo=dt.timezone.utc)
                return d+dt.timedelta(days=(6-d.weekday())%7)
            offset=-4 if sunday(3,8,7)<=utc<sunday(11,1,6) else -5
        require(offset is not None,"Install tzdata for this zone")
        local=utc.astimezone(dt.timezone(dt.timedelta(hours=offset)))
    return local.replace(minute=0,second=0).isoformat(timespec="minutes")

def company(x):
    return "id:"+x["brand_id"] if x.get("brand_id") else "label:"+x["brand"]

def momentum(rows,end):
    # Publication counts are descriptive. Avoid a named state on one-account samples.
    windows=[[],[]]
    for x in rows:
        age=(end-dt.date.fromisoformat(x["date"])).days
        if 0<=age<14:windows[age//7].append(x)
    cur,old=windows
    accounts=len({(x["platform"],x["account"]) for x in cur})
    if len(cur)+len(old)<3 or accounts<2:label="unknown"
    elif accounts>=6 and len(cur)>=10:label="crowded"
    elif not old:label="early"
    elif len(cur)>=2*len(old):label="rising"
    elif len(cur)<len(old):label="falling"
    else:label="steady"
    return dict(state=label,current=len(cur),prior=len(old),accounts=accounts,
                current_from=str(end-dt.timedelta(days=6)),previous_from=str(end-dt.timedelta(days=13)),
                through=str(end),ids=[r["id"] for r in cur+old])

def explore(view,rows,args):
    mode=args["mode"]
    history=list(view.get("_archive",{}).values()) or rows
    if mode in ("daily_metrics","formats"):rows=history
    if not rows:return []
    end=dt.date.fromisoformat(args.get("as_of",view["as_of"]))
    buckets=defaultdict(list)
    for x in rows:
        if any(x.get(k)!=args[k] for k in ("brand_id","platform","account","topic") if k in args):continue
        if mode in ("reach","official"):
            if not 0<=(end-dt.date.fromisoformat(x["date"])).days<30:continue
            if x.get("raw_id") and not x.get("published_at"):continue
            if mode=="official" and x.get("attribution")!="official":continue
        if mode=="slideshows" and x["kind"]!="carousel" and x.get("media_type")!="photo_sequence":continue
        if mode=="formats":
            key=(x.get("format_id"),x.get("format_version"),x["format"])
        elif mode in ("companies","reach","official"):key=company(x)
        elif mode=="publishing_hours":key=hour(x.get("published_at"),args.get("zone","UTC"))
        elif mode=="momentum":
            if not 0<=(end-dt.date.fromisoformat(x["date"])).days<14:continue
            key=x["format"]
        elif mode in ("categories","niches"):
            field="category" if mode=="categories" else "niche"
            if field not in x:continue
            key=(x.get(field+"_id"),x[field])
        elif mode=="daily_metrics":
            if not x.get("observed_at"):continue
            key=(x["item_id"],x["observed_at"][:10])
        else:key=x["id"]
        buckets[key].append(x)
    result=[]
    for key,group in buckets.items():
        group.sort(key=lambda x:(x.get("observed_at",x["date"]),x["id"]))
        last=group[-1]
        if mode=="daily_metrics":
            result.append(dict(value=key[1],item=key[0],account=last["account"],platform=last["platform"],
                views=last["views"],likes=last.get("likes"),id=last["id"],observations=len(group),
                ids=[x["id"] for x in group]))
            continue
        if mode=="hooks":
            result.append(dict(value=last["hook"],id=last["id"],lift=last["lift"],**classify(last["hook"])))
            continue
        if mode=="slideshows":
            result.append(dict(value=last["hook"],id=last["id"],media_type=last.get("media_type","carousel")))
            continue
        if mode=="momentum":
            result.append(dict(value=key,**momentum(group,end)))
            continue
        extra={}
        if mode in ("companies","reach","official"):
            extra=dict(company_key=key,brand=last["brand"],declared_id=last.get("brand_id"))
            if mode!="companies":
                original=len(group)
                # A canonical ID is an explicit cross-network identity supplied by the operator.
                # Keep the newest observation per source, never sum cumulative snapshots.
                group=list({("canonical",x["canonical_id"]) if x.get("canonical_id") else ("row",x.get("item_id",x["id"])):x for x in group}.values())
                measured=[x["views"] for x in group if x["views"] is not None]
                extra.update(views=sum(measured) if measured else None,measured=len(measured),
                             excluded_copies=original-len(group),through=str(end),days=30)
            key=last["brand"]
        elif mode=="formats":
            extra=dict(format_id=key[0],version=key[1],retired=last.get("retired",False))
            key=key[-1]
        elif mode in ("categories","niches"):
            extra=dict(taxonomy=mode,term_id=key[0])
            key=key[-1]
        result.append(dict(value=key,count=len(group),ids=[x["id"] for x in group],**extra))
    if mode=="publishing_hours":return sorted(result,key=lambda x:x["value"])
    if mode=="daily_metrics":return sorted(result,key=lambda x:(x["value"],x["item"]),reverse=True)
    return sorted(result,key=lambda x:(-(x.get("views") or 0),-x.get("count",0),x.get("value","")))
