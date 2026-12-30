"""Reproduce the separate frozen public activity stress test. No raw data retained."""
import argparse,datetime as dt,hashlib,json,math,time
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request,urlopen
from urllib.error import URLError
from statistics import median
from collections import Counter

FIRST=dt.date(2022,1,1)
DAYS=1461
SPLIT=1022
TITLES={"en":["Coffee","Dubai","Saudi_Arabia","Artificial_intelligence"],
        "ar":["قهوة","دبي","السعودية","ذكاء_اصطناعي"]}
API="https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
def fetch(language,title):
    assert title in TITLES[language]
    uri=API+language+".wikipedia.org/all-access/user/"+quote(title,safe="")+"/daily/20220101/20260101"
    req=Request(uri,headers={"User-Agent":"FlowstackResearch/2.0 (https://github.com/TheHalfmoon/Flowstack)"})
    with urlopen(req,timeout=15) as r:
        if r.url!=uri:raise ValueError("Unexpected redirect")
        items=json.loads(r.read(800000))["items"]
    series=[None]*(DAYS+1)
    for row in items:
        if (row["project"],row["article"],row["agent"],row["access"],row["granularity"])!=(language+".wikipedia",title,"user","all-access","daily"):
            raise ValueError("Unexpected series")
        at=dt.datetime.strptime(row["timestamp"],"%Y%m%d00").date()
        i=(at-FIRST).days
        n=row["views"]
        if i<0 or i>DAYS or series[i] is not None or type(n) is not int or n<0:
            raise ValueError("Invalid date or count")
        series[i]=n
    return series

def cases(series):
    if len(series)!=DAYS+1:raise ValueError("Unexpected horizon")
    development=series[:SPLIT]
    if None in development:return None,[],{"incomplete_development":DAYS-SPLIT}
    threshold=sorted(development)[math.ceil(SPLIT*0.95)-1]
    exclusions=Counter()
    decisions=[]
    for i in range(SPLIT,DAYS):
        previous=series[i-12:i]
        if series[i] is None or None in previous:
            exclusions["missing_input"]+=1
            continue
        if series[i+1] is None:
            exclusions["missing_label"]+=1
            continue
        base=median(previous)
        if base<=0 or previous[-1]<=0:
            exclusions["nonpositive_denominator"]+=1
            continue
        decisions.append((series[i+1]>=threshold,series[i]>=3*base,series[i]>=3*previous[-1]))
    return threshold,decisions,dict(exclusions)

def score(decisions,model):
    bins=Counter(("t" if row[0]==row[model] else "f")+("p" if row[model] else "n") for row in decisions)
    tp,tn,fp,fn=(bins[k] for k in ("tp","tn","fp","fn"))
    ratio=lambda a,b:a/b if b else None
    return dict(tp=tp,tn=tn,fp=fp,fn=fn,n=len(decisions),precision=ratio(tp,tp+fp),recall=ratio(tp,tp+fn),
                false_positive_rate=ratio(fp,tn+fp),weighted_cost=2*fp+fn)

def run(approve,provider=fetch):
    if approve is not True:raise ValueError("Explicit permission required")
    result={"decision":"INCONCLUSIVE for social posts and language quality","split_date":str(FIRST+dt.timedelta(days=SPLIT)),
            "through":"2025-12-31","label_end":"2026-01-01","source":"Wikimedia Analytics CC0 1.0",
            "retrieved":str(dt.datetime.now(dt.timezone.utc).date()),"cohorts":{}}
    blocked=False
    for language,titles in TITLES.items():
        decisions=[]
        inventory=[]
        for title in titles:
            if blocked:
                inventory.append(dict(title=title,unavailable="Deferred after rate limit"))
                continue
            try:
                data=provider(language,title)
                threshold,values,excluded=cases(data)
                first=json.dumps(data,separators=(",",":")).encode("utf8")
                inventory.append(dict(title=title,threshold=threshold,days=len(data)-data.count(None),
                                      eligible=len(values),excluded=excluded,sha256=hashlib.sha256(first).hexdigest()))
                decisions.extend(values)
            except (URLError,TimeoutError,ValueError,KeyError) as exc:
                blocked=getattr(exc,"code",None)==429
                inventory.append(dict(title=title,unavailable=type(exc).__name__,status=getattr(exc,"code",None)))
            if provider is fetch:time.sleep(.25)
        candidate=score(decisions,1)
        simple=score(decisions,2)
        enough=(candidate["n"]>=200 and candidate["tp"]+candidate["fn"]>=30 and candidate["tn"]+candidate["fp"]>=100
                and all("threshold" in s and s["threshold"] is not None for s in inventory))
        passed=(enough and candidate["precision"] is not None and candidate["precision"]>=.8
                and candidate["recall"]>=.65 and candidate["false_positive_rate"]<=.05
                and candidate["weighted_cost"]<simple["weighted_cost"])
        result["cohorts"][language]=dict(series=inventory,candidate=candidate,comparator=simple,
             diagnostic="pass" if passed else "fail" if enough and candidate["precision"] is not None else "inconclusive")
    return result

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--approve",action="store_true")
    args=ap.parse_args()
    print(json.dumps(run(args.approve),ensure_ascii=False,indent=2))
