"""Local publication history and watch receipts. No dispatch to an external service."""
from collections import Counter
import calendar,datetime as dt,re
from ledger import digest,require,dumps,plain

def empty():return {"editions":[],"alerts":[]}

def month_end(month):
    require(isinstance(month,str) and re.fullmatch("[0-9]{4}-(0[1-9]|1[0-2])",month),"Use YYYY-MM")
    first=dt.date.fromisoformat(month+"-01")
    return first.replace(day=calendar.monthrange(first.year,first.month)[1])

def validate(j):
    require(isinstance(j,dict) and {"editions","alerts"}<=set(j)<={"editions","alerts","delivery"},"Invalid local journal")
    require(isinstance(j["alerts"],list) and len(j["alerts"])<=10000 and
            all(plain(k,128) for k in j["alerts"]) and len(set(j["alerts"]))==len(j["alerts"]),"Invalid alert list")
    require(isinstance(j["editions"],list) and len(j["editions"])<=500,"Invalid editions")
    if "delivery" in j:
        import distribution
        distribution.validate(j["delivery"])
    numbers=Counter()
    for entry in j["editions"]:
        require(isinstance(entry,dict) and set(entry)=={"month","number","data","citation","closed","observed_through"},"Invalid edition")
        period=entry["month"]
        month_end(period)
        numbers[period]+=1
        require(type(entry["number"]) is int and entry["number"]==numbers[period] and type(entry["closed"]) is bool,"Invalid revision")
        require(plain(entry["observed_through"],10),"Invalid record date")
        dt.date.fromisoformat(entry["observed_through"])
        require(isinstance(entry["data"],list) and entry["data"],"Empty report")
        for x in entry["data"]:
            require(isinstance(x,dict) and set(x)=={"id","brand","date","account","platform","views","format","outlier"},"Invalid report fields")
            require(all(plain(x[k],128) for k in ("id","date","brand","format","platform","account")) and x["date"][:7]==period,"Invalid report scope")
            dt.date.fromisoformat(x["date"])
            require(type(x["outlier"]) is bool and (x["views"] is None or type(x["views"]) is int and 0<=x["views"]<2**53),"Invalid measurements")
        require(entry["citation"]==digest({k:v for k,v in entry.items() if k!="citation"}),"Report checksum failed")
    require(len(dumps(j).encode())<=8*1024*1024,"Journal exceeds 8 MiB. Back up and start another profile.")
    return j

def describe(entry,lang,expand):
    data=entry["data"]
    ar=lang=="ar"
    result={k:v for k,v in entry.items() if k!="data"}
    result.update(count=len(data),accounts=len({(r["platform"],r["account"]) for r in data}),
                  formats=len({r["format"] for r in data}),standouts=sum(x["outlier"] for x in data))
    if entry["number"]>1:
        result["notice"]="إصدار منقح. تبقى النسخة السابقة متاحة." if ar else "Revised after new evidence. Earlier versions remain available."
    if expand:
        result.update(ids=[r["id"] for r in data],records=data)
    return result

def execute(view,name,args):
    journal=view["_journal"]
    if name in ("review_delivery","simulate_delivery"):
        import distribution
        from ledger import decode
        command=decode(args["command"].encode("utf8"))
        require(type(command) is dict,"Expected an action")
        change=command.get("action") not in ("view","status","preview")
        require(change==(name=="simulate_delivery"),"Select the matching delivery operation")
        result=distribution.apply(journal.get("delivery",{}),command)
        if change:journal["delivery"]=result["state"]
        return [result["result"]]
    entries=journal["editions"]
    month=args.get("month")
    if month:end=month_end(month)
    lang=args.get("language","en")
    if name=="watch_alerts":
        watch=set(view["settings"]["watch"])
        known=set(journal["alerts"])
        fresh=[r for r in view["rows"] if r["brand"] in watch and r["id"] not in known]
        fresh=sorted(fresh,key=lambda r:(r["last_seen"],r["id"]))[:100]
        journal["alerts"].extend(r["id"] for r in fresh)
        return [dict(id=r["id"],brand=r["brand"],date=r["last_seen"],hook=r["hook"]) for r in fresh]
    matches=[e for e in entries if not month or e["month"]==month]
    if name=="archive_month":
        data=[{k:x[k] for k in ("id","brand","date","account","platform","views","format","outlier")}
              for x in view["rows"] if x["date"][:7]==month and (not x.get("raw_id") or x.get("published_at"))]
        data.sort(key=lambda x:(x["date"],x["id"]))
        require(data,"No publications in this month")
        closed=end<dt.datetime.now(dt.timezone.utc).date()
        if matches and matches[-1]["data"]==data and matches[-1]["closed"]==closed:
            return [describe(matches[-1],lang,True)]
        entry=dict(month=month,number=len(matches)+1,closed=closed,data=data,observed_through=view["as_of"])
        entry["citation"]=digest(entry)
        entries.append(entry)
        return [describe(entry,lang,True)]
    if args.get("citation"):
        found=[e for e in matches if e["citation"]==args["citation"]]
        require(len(found)==1,"Unknown monthly citation")
        return [describe(found[0],lang,True)]
    return [describe(e,lang,False) for e in reversed(matches)]
