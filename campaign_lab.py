"""A controlled opening comparison and descriptive intervals. No posting or tracking."""
from math import sqrt
from collections import defaultdict


def interval(successes,trials):
    """Two-sided 95% Wilson score interval for independent binary outcomes."""
    if type(successes) is not int or type(trials) is not int or not 0<=successes<=trials or trials==0:
        raise ValueError("Check successful outcomes and trial count")
    z=1.959963984540054
    p=successes/trials
    z2=z*z
    center=(p+z2/(2*trials))/(1+z2/trials)
    radius=z*sqrt((p*(1-p)+z2/(4*trials))/trials)/(1+z2/trials)
    return [round(max(0.,center-radius),6),round(min(1.,center+radius),6)]


def plan_pair(plan,tr):
    first,second=plan["concepts"][:2]
    plan["method"]=tr("Randomly split eligible viewers 50/50. Use the same audience, placement, spend, duration and release window. Count a viewer once. Set a stopping date before you start.",
                      "قسّم المشاهدين المؤهلين عشوائيًا بالتساوي. ثبّت الجمهور والموضع والإنفاق والمدة وفترة العرض. احسب كل مشاهد مرة وحدد موعد التوقف مسبقًا.")
    plan["common_script"]=first["shots"][1:]
    plan["variants"]=[]
    for key,c in zip(("A","B"),(first,second)):
        example=c["evidence"]
        plan["variants"].append(dict(variant=key,opening=c["opening"],test_day=second["shoot_on"],
            opening_visual=first["shots"][0]["shot"],source_id=example["id"] if example else None,
            basis="observed example" if example else "untested hypothesis"))
    plan["review_required"]=plan["stale"] or plan["legacy"] or any(not x["source_id"] for x in plan["variants"])
    plan["caution"]=tr("A cited post illustrates an idea. It cannot establish a causal effect or a sale.",
                       "المنشور الموثق يوضح الفكرة ولا يثبت أثرًا سببيًا أو عملية شراء.")


def results(records):
    groups=defaultdict(list)
    for r in records:groups[(r["campaign"],r["metric"],r["hypothesis"],r["variant"])].append(r)
    out=[]
    for (campaign,metric,hypothesis,variant),g in groups.items():
        g.sort(key=lambda r:(r["date"],r["id"]))
        n=sum(r["trials"] for r in g)
        y=sum(r["successes"] for r in g)
        out.append(dict(campaign=campaign,metric=metric,hypothesis=hypothesis,variant=variant,
                        successes=y,trials=n,rate=round(y/n,6),wilson95=interval(y,n),
                        start=g[0]["date"],end=g[-1]["date"],batches=len(g),
                        ids=list(dict.fromkeys(r["id"] for r in g)),causal_effect=None))
    return sorted(out,key=lambda x:(x["campaign"],x["metric"],x["hypothesis"],-x["rate"],x["variant"]))
