"""Seeded falsification exercises. Uses no customer or vendor records."""
import csv,random,sys,platform,time,statistics,json,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import engine as e
from datetime import date,timedelta

def corpus():
    rng=random.Random(7301)
    rows=[];selected=set()
    for a in range(200):
        baseline=round(500*10**(a/90))
        for i in range(25):
            noise=rng.uniform(.72,1.28)
            views=round(baseline*noise)
            ident=f"EX-{a}-{i}"
            if i==24 and a%8==0:
                selected.add(ident)
                views=round(views*rng.uniform(3.3,7))
            rows.append(dict(id=ident,brand=f"Brand {a%12}",account=f"account {a}",platform="Synthetic",
                date=str(date(2026,1,1)+timedelta(days=i)),kind="video",views=views,format="demo",
                topic=("growing" if (i>=18 and a%3==0) or (i<18 and a%10==0) else "other"),
                hook="How many examples?",source="https://fixture.example/"+ident))
    return rows,selected

cases={"en":[("I would buy this","purchase"),("Where can I order it?","purchase"),("Is it in stock?","purchase"),
 ("Any discount?","purchase"),("Does the lid fit?","question"),("When did it launch?","question"),
 ("It leaks every day","objection"),("The price is too much","objection"),("I don't want to buy it","objection"),
 ("Love this","other"),("My old order arrived yesterday","other"),("Great colors","other")],
 "ar":[("كم السِّعر؟","purchase"),("بكم هذا؟","purchase"),("من وين أطلبه؟","purchase"),("عندكم توصيل؟","purchase"),
 ("هل يناسب الأطفال؟","question"),("كيف أستخدمه؟","question"),("غالي مرّة","objection"),("الغطاء يسرب","objection"),
 ("ما أبي أشتريه","objection"),("وصل الطلب أمس","other"),("شكراً لكم","other"),("لون جميل","other")]}
def main():
    rows,truth=corpus()
    ticks=[];data=e.validate(dict(rows=rows))
    for _ in range(5):
        start=time.perf_counter()
        v=e.state(data,1,"test");size=len(e.encode(v).encode())
        ticks.append((time.perf_counter()-start)*1000)
    last=[x for x in v["rows"] if x["date"]=="2026-01-25"]
    top=lambda items:len(truth&set(e.ids(items[:10])))/10
    flagged={x["id"] for x in last if x["outlier"]}
    output=dict(seed=7301,system=platform.platform(),python=sys.version,items=len(rows),input_bytes=len(e.encode(rows).encode()),
      state_bytes=size,state_ms=ticks,median_ms=statistics.median(ticks),holdout=len(last),
      planted=len(truth),true_positive=len(flagged&truth),false_positive=len(flagged-truth),missed=len(truth-flagged),
      p10_multiple=top(last),p10_views=top(sorted(last,key=lambda x:-x["views"])),top_topic=v["trends"][0]["topic"])
    output["language"]={}
    for lang,samples in cases.items():
        tests=[dict(text=text,truth=gold,predicted=e.label(text)) for text,gold in samples]
        counts=collections.Counter(x["truth"]+" → "+x["predicted"] for x in tests)
        output["language"][lang]=dict(correct=sum(x["truth"]==x["predicted"] for x in tests),total=len(tests),matrix=counts,cases=tests)
    print(json.dumps({k:v for k,v in output.items() if k!="language"}))
    print({k:v["correct"] for k,v in output["language"].items()})
    Path(sys.argv[1]).write_text(json.dumps(output,indent=2,ensure_ascii=False),encoding="utf8")
if __name__=="__main__":main()
