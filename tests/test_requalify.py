"""Independent acceptance cases for P028, P045, P050 and P052."""
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import json
from pathlib import Path
import tempfile
from threading import Barrier
import unittest

from engine import Conflict, Store


def event(key, day, *, account="desk", observed=None, **overrides):
    link="https://studio.example/posts/"+key
    row=dict(id=key, account=account, brand="Atlas", platform="Reels", kind="video",
             source=link, url=link, topic="Mugs", format="Demonstration", hook="One cup",
             published_at=day+"T01:00:00Z", observed_at=(observed or day)+"T23:00:00Z", views=100)
    return dict(row, **overrides)


def call(store, name, *, approve=False, **args):
    return store.request("call",dict(**store.request("token"), name=name, arguments=args, approve=approve))


class Requalify(unittest.TestCase):
    def setUp(self):
        scratch=tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.path=Path(scratch.name)/"probe.sqlite"
        self.store=Store(self.path)

    def load(self, rows):
        raw=json.dumps(dict(schema="flowstack/2",observations=rows),ensure_ascii=False).encode()
        body=dict(**self.store.request("token"), format="json", bytes=base64.b64encode(raw).decode())
        plan=self.store.request("preview",body)
        self.assertEqual(plan["rejected"],[])
        result=self.store.request("ingest",dict(**body,confirm=True,receipt=plan["receipt"]))
        self.assertEqual(result["accepted"],len(rows))
        return {row["raw_id"]:row["id"] for row in self.store.request("state")["rows"]}

    def test_P028_two_fortnights_across_leap_day(self):
        refs=self.load([
            event("too-early","2024-02-15"),
            event("first","2024-02-16"),
            event("leap","2024-02-29"),
            event("march","2024-03-01"),
            event("last","2024-03-14"),
            event("future","2024-03-15"),
            event("late","2024-02-29",observed="2024-03-15"),
            event("different-format","2024-03-01",format="Review"),
            event("different-topic","2024-03-14",topic="Mugs and plates"),
        ])
        report=call(self.store,"history",days=14,through="2024-03-14",
                    format="Demonstration",niche="Mugs")
        self.assertCountEqual(report["evidence"],[refs[k] for k in ("first","leap","march","last")])
        self.assertEqual(len(report["items"]),2)
        by_period={item["period"]:item for item in report["items"]}
        for period,start,end,members in [
            ("previous","2024-02-16","2024-02-29",["first","leap"]),
            ("current","2024-03-01","2024-03-14",["march","last"]),
        ]:
            group=by_period[period]
            self.assertEqual((group["start"],group["end"],group["days"],group["count"]),(start,end,14,2))
            self.assertCountEqual(group["ids"],[refs[k] for k in members])
            expected=[]
            for offset in range(14):
                day=str(date.fromisoformat(start)+timedelta(days=offset))
                if day in (start,end):
                    expected.append((day,1,"partial"))
                else:
                    expected.append((day,0,"unknown"))
            self.assertEqual([(d["date"],d["count"],d["coverage"]) for d in group["coverage"]],expected)

    def test_P045_intent_neutral_and_absent_across_surfaces(self):
        refs=self.load([
            event("first","2026-04-01",account="positive",comments=["كم السعر؟"]),
            event("second","2026-04-01",account="neutral",comments=["Nice lighting!"]),
            event("last","2026-04-01",account="missing",review="Where can I buy this?"),
        ])
        expected=[("positive",1,1,0.66667),("neutral",1,0,0.33333),("missing",0,0,None)]
        for name in ("state","creators","find_creators","creator_fit"):
            with self.subTest(surface=name):
                if name=="state":
                    items=self.store.request("state")["creators"]
                else:
                    result=call(self.store,name,**({"query":"Mugs"} if name=="creator_fit" else {}))
                    self.assertCountEqual(result["evidence"],refs.values())
                    items=result["items"]
                self.assertEqual([(v["account"],v["comments"],v["purchase"],v["score"]) for v in items],expected)
                for item,key in zip(items,("first","second","last"),strict=True):
                    self.assertEqual(item["ids"],[refs[key]])
                    self.assertEqual(item["measure"],"comment_purchase_intent")
                    self.assertIsNone(item["confirmed_sales"])

    def test_P045_duplicate_variants_count_once_per_post(self):
        refs=self.load([
            event("a","2026-04-01",comments=["كم السِّعر؟","كم السعر؟","Nice lighting!","NICE LIGHTING!"]),
            event("b","2026-04-02",comments=["كم السعر؟"]),
        ])
        for name,args in (("creators",{}),("creator_fit",{"query":"Mugs"})):
            with self.subTest(surface=name):
                creator,=call(self.store,name,**args)["items"]
                self.assertCountEqual(creator["ids"],refs.values())
                self.assertEqual((creator["comments"],creator["purchase"],creator["score"]),(3,2,0.6))
                self.assertIsNone(creator["confirmed_sales"])

    def test_P050_delete_only_audience_and_regenerate(self):
        rows=[]
        for account,topic,peak in (("high","Coffee",1000),("target","السفر",400)):
            for day in range(1,5):
                rows.append(event(account+str(day),f"2026-05-{day:02d}",account=account,
                                  topic=topic,views=peak if day==4 else 100))
        refs=self.load(rows)
        call(self.store,"memory",action="save",key="another",value="keep",approve=True)
        baseline=call(self.store,"briefing")
        self.assertEqual([i["id"] for i in baseline["items"]],[refs["high4"],refs["target4"]])
        call(self.store,"manage_memory",action="save",key="audience",value="السفر حذف٨",approve=True)
        ranked=call(Store(self.path),"get_briefing")
        self.assertEqual([(i["id"],i["relevance"]) for i in ranked["items"]],
                         [(refs["target4"],0.5),(refs["high4"],0)])
        call(self.store,"memory",action="delete",key="audience",approve=True)
        fresh=Store(self.path)
        self.assertEqual(call(fresh,"manage_memory",action="read")["items"],[dict(key="another",value="keep")])
        self.assertEqual(call(fresh,"get_briefing"),baseline)
        self.assertNotIn("حذف٨",json.dumps(fresh.request("backup"),ensure_ascii=False))

    def race(self,limit):
        initial={f"existing-{i}" for i in range(limit-1)}
        store=self.store
        store.request("replace",dict(**store.request("token"),confirm=True,
                                      data=dict(rows=[],settings=dict(watch=sorted(initial)))))
        if limit!=500:
            call(store,"watch_limit",limit=limit,approve=True)
        contenders=("east","غرب")
        peers=[Store(self.path),Store(self.path)]
        token=store.request("token")
        gate=Barrier(2,timeout=15)

        def follow(peer,brand):
            snapshot=peer.request("token")
            gate.wait()
            try:
                peer.request("call",dict(**snapshot,name="manage_watchlist",approve=True,
                                         arguments=dict(action="add",brand=brand)))
                return brand
            except Conflict:
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            winners=[b for b in pool.map(follow,peers,contenders) if b is not None]
        self.assertEqual(len(winners),1)
        winner,=winners
        loser,=set(contenders)-set(winners)
        expected=initial|{winner}
        fresh=Store(self.path)
        self.assertEqual(fresh.request("version"),token["revision"]+1)

        def verify():
            actual=Store(self.path).request("state")["settings"]["watch"]
            self.assertCountEqual(actual,expected)
            self.assertEqual(len(actual),limit)

        verify()
        before=fresh.request("token")
        with self.assertRaises(ValueError) as denied:
            call(fresh,"watch",action="add",brand=loser,approve=True)
        self.assertNotIsInstance(denied.exception,Conflict)
        if limit!=500:
            with self.assertRaises(ValueError):
                call(fresh,"watch_limit",limit=limit-1,approve=True)
        self.assertEqual(fresh.request("token"),before)
        call(fresh,"watch",action="add",brand=winner,approve=True)
        verify()
        call(fresh,"watch",action="remove",brand=winner,approve=True)
        self.assertCountEqual(fresh.request("state")["settings"]["watch"],initial)
        call(fresh,"manage_watchlist",action="add",brand=winner,approve=True)
        verify()

    def test_watch_race_P052_default_500(self):
        self.race(500)

    def test_watch_race_P052_configured_two(self):
        self.race(2)
