import base64,csv,io,json,sqlite3,tempfile,unittest,threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from app import Protocol
from engine import Store,Conflict,enrich,validate
from ledger import dumps,reference
from sample import demo
from scenario_fixture import dataset

def packet(s,doc,fmt="json",**more):
    raw=doc if isinstance(doc,bytes) else dumps(doc).encode()
    return dict(**s.request("token"),format=fmt,bytes=base64.b64encode(raw).decode(),**more)
def submit(s,doc,fmt="json",**more):
    body=packet(s,doc,fmt,**more)
    plan=s.request("preview",body)
    return s.request("ingest",dict(**body,receipt=plan["receipt"],confirm=True))

class Ledger(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.db=Path(self.temp.name)/"a.db";self.s=Store(self.db)
        self.doc=dataset();self.row=self.doc["observations"][0]
    def batch(self,*rows):return dict(schema="flowstack/2",observations=list(rows))
    def test_strict_import(self):
        s=self.s
        for raw in (b'{"rows":[],"rows":[]}',b'{"rows":[],"settings":{"memory":{"x":"\xff"}}}',b'{"a":NaN}',b'[]'):
            with self.assertRaises(ValueError):s.request("preview",packet(s,raw))
        x=self.row
        result=submit(s,self.batch(x,dict(x,views=True),dict(x,observed_at="2020-01-01T00:00:00Z"),dict(x,views=2),dict(x,source="ftp://x"),dict(x,id=None),dict(x,platform=[]),dict(x,views=2**53)))
        self.assertEqual((result["accepted"],len(result["rejected"])),(1,7))
        replay=submit(s,self.batch(x,dict(x,observed_at="2026-12-02T10:00:00+02:00")))
        self.assertEqual(replay["duplicates"],2)
        self.assertEqual(s.request("version"),2)
        bad=packet(s,self.batch(dict(x,id="other")))
        receipt=s.request("preview",bad)["receipt"]
        with self.assertRaises(ValueError):s.request("ingest",dict(**packet(s,self.batch(dict(x,id="else"))),receipt=receipt,confirm=True))
        self.assertEqual(s.request("version"),2)
    def test_csv(self):
        x=dict(self.row);del x["comments"]
        buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=list(x));w.writeheader();w.writerow(x);w.writerow(dict(x,views="-1"))
        result=submit(self.s,buf.getvalue().encode(),"csv")
        self.assertEqual((result["accepted"],result["rejected"][0]["row"]),(1,2))
        self.assertEqual(self.s.request("backup")["observations"],[x])
    def test_authority(self):
        s=self.s
        self.assertFalse(s.request("state")["rows"])
        s.request("demo",dict(revision=1,confirm=True))
        with self.assertRaises(ValueError):submit(s,self.doc)
        submit(s,self.doc,new_history=True)
        self.assertFalse(any(r["id"].startswith("P1-") for r in Store(self.db).request("state")["rows"]))
        expected=len({(r["platform"],r["account"],r["id"]) for r in self.doc["observations"]})
        self.assertEqual(expected,len(s.request("state")["rows"]))
        self.assertEqual(len({r["id"] for r in s.request("state")["rows"]}),expected)
    def test_history(self):
        s=self.s;x=self.row
        submit(s,self.doc)
        past=s.request("state")["rows"]
        later=dict(x,observed_at="2026-12-03T08:00:00Z",views=300)
        submit(s,self.batch(later))
        old=s.request("call",dict(**s.request("token"),name="get_evidence",arguments={"id":reference(x)}))
        self.assertEqual(old["items"][0]["views"],100)
        rec=next(r for r in s.request("state")["rows"] if r["id"]==reference(later))
        self.assertEqual((rec["delta_views"],rec["velocity"]),(200,8.33333))
        self.assertEqual(past,s.request("state",dict(**s.request("token"),sequence=1))["rows"])
        b=s.request("backup")
        fresh=Store(Path(self.temp.name)/"b.db")
        self.assertFalse(fresh.request("state")["rows"])
        submit(fresh,b)
        for key in ("rows","settings","demo","as_of","sequence"):
            self.assertEqual(fresh.request("state")[key],s.request("state")[key])
        self.assertNotEqual(fresh.request("token")["collection"],b["collection"])
        b["observations"][-1]["id"]=None
        before=fresh.request("backup")
        with self.assertRaises(ValueError):submit(fresh,b)
        self.assertEqual(fresh.request("backup"),before)
    def test_backfill(self):
        s=self.s;rows=self.doc["observations"][:4]
        submit(s,self.batch(*rows[1:]))
        first=s.request("state")["rows"]
        self.assertTrue(all(r["lift"] is None for r in first))
        submit(s,self.batch(rows[0]))
        self.assertEqual(s.request("state")["rows"][0]["lift"],1)
        self.assertEqual(s.request("state",dict(**s.request("token"),sequence=1))["rows"],first)
    def test_history_uses_its_own_cutoff_and_report_resolves_old_peers(self):
        from report import render
        rows=[dict(r,views=100*i) for i,r in enumerate(self.doc["observations"][:4],1)]
        submit(self.s,self.batch(*rows,dict(rows[0],observed_at="2026-12-06T08:00:00Z",views=800)))
        token=self.s.request("token")
        observed=self.s.request("call",dict(**token,name="history",arguments={"through":"2026-12-05","days":5}))
        self.assertEqual((observed["items"][0]["count"],observed["items"][0]["median_views"]),(4,250))
        self.assertIn(reference(rows[0]),render(self.s.request("report",token)))
    def test_large_restore_and_mixed_import(self):
        s=self.s
        submit(s,self.doc)
        b=s.request("backup")
        fresh=Store(Path(self.temp.name)/"other.db")
        fresh.request("restore_file",dict(**fresh.request("token"),confirm=True,backup=b))
        self.assertEqual(fresh.request("state")["rows"],s.request("state")["rows"])
        with self.assertRaises(ValueError):submit(s,self.batch(dict(self.row,id="live",source="https://www.youtube.com/data")))
        self.assertEqual(b,s.request("backup"))
    def test_cutoff(self):
        s=self.s;rows=self.doc["observations"][:4]
        rows.append(dict(rows[0],id="delayed",published_at="2026-12-03T23:30:00Z",observed_at="2026-12-05T21:00:00Z",views=8000))
        submit(s,self.batch(*rows))
        item=next(x for x in s.request("state")["rows"] if x["raw_id"]=="clip-04")
        self.assertEqual(item["baseline"],100)
        self.assertNotIn(reference(rows[-1]),item["peers"])
    def test_writer_and_client(self):
        s=self.s
        bot=Protocol(s)
        def rpc(method,**params):
            return bot.dispatch(dict(jsonrpc="2.0",id=1,method=method,params=params))
        self.assertIn("error",rpc("tools/list"))
        rpc("initialize");bot.dispatch(dict(jsonrpc="2.0",method="notifications/initialized"))
        self.assertTrue(rpc("tools/call",name="feedback",arguments={"message":"test"})["result"]["isError"])
        body=packet(s,self.doc);old=s.request("token")
        body.update(confirm=True,receipt=s.request("preview",body)["receipt"])
        def commit(i):
            try:s.request("ingest",body);return 1
            except Conflict:return 0
        with ThreadPoolExecutor(2) as pool:self.assertEqual(sum(pool.map(commit,[1,2])),1)
        for action in ("backup","report","state"):
            with self.assertRaises(Conflict):s.request(action,old)
        self.assertEqual(rpc("resources/read",uri="flowstack://collection")["error"]["code"],-32001)
    def test_exact(self):
        b=2251799813685249
        for length in (120,121,128):
            raw=[dict(demo()[0],brand="A"*length,id=f"{d}-{i}",date=f"2026-01-0{d}",views=b+i) for d in range(1,4) for i in [0,1]]
            raw.append(dict(raw[-1],id="test",date="2026-01-04",views=3*b+1))
            self.assertFalse(enrich(validate({"rows":raw})["rows"])[0]["outlier"])
            self.s.request("replace",dict(**self.s.request("token"),data={"rows":raw},confirm=True))
            self.assertEqual(len(self.s.request("call",dict(**self.s.request("token"),name="sprint",arguments=dict(brand="A"*length,product="Mug")))["items"][0]["briefs"]),4)
    def test_streaming_replay(self):
        from ledger import project,events
        from engine import state,operate
        batch=[dict(self.row,id=k,account=a) for a in ("a","ق","A") for k in ("9","10","ب","ا")]
        submit(self.s,self.batch(*reversed(batch)))
        submit(self.s,self.doc)
        for seq in (1,2):
            with __import__("contextlib").closing(sqlite3.connect(self.db)) as c:
                expected=project(events(c,seq))
            key=dict(**self.s.request("token"),sequence=seq)
            actual=self.s.request("state",key)
            self.assertEqual(expected,actual["rows"])
            args={"brands":["Atlas"]}
            self.assertEqual(operate(actual,"compare",args),self.s.request("call",dict(**key,name="compare",arguments=args)))

    def test_prior_day_arrives_between_decisions(self):
        prior=[dict(x,views=v) for x,v in zip(self.doc["observations"],(100,200,10))]
        early=dict(self.row,id="early",published_at="2026-12-04T00:00:00Z",observed_at="2026-12-05T00:00:00Z")
        middle=dict(self.row,id="mid",published_at="2026-12-03T23:55:00Z",observed_at="2026-12-05T01:00:00Z",views=990)
        late=dict(self.row,id="late",published_at="2026-12-04T02:00:00Z",observed_at="2026-12-05T02:00:00Z")
        submit(self.s,self.batch(late,early,*prior,middle))
        rows={x["raw_id"]:x for x in self.s.request("state")["rows"]}
        self.assertEqual(rows["early"]["peers"],[reference(x) for x in prior])
        self.assertEqual(rows["early"]["baseline"],100)
        self.assertEqual(rows["late"]["peers"],[reference(x) for x in prior+[middle]])
        self.assertEqual(rows["late"]["baseline"],200)

    def test_dense_peers(self):
        import ledger
        events=[dict(row,id=f"{day}-{i}") for day,row in enumerate(self.doc["observations"][:2]) for i in range(2000)]
        rows=ledger.project(reversed(events))
        next_day=[r for r in rows if r["date"]=="2026-12-02"]
        self.assertEqual(len(next_day),2000)
        self.assertEqual(len(next_day[0]["peers"]),2000)
        self.assertTrue(all(x["peers"] is next_day[0]["peers"] for x in next_day))

    def test_large(self):
        s=self.s
        rows=self.doc["observations"][:4]
        rows[-1]=dict(rows[-1],views=400)
        rows.extend(dict(self.row,id=str(i),account=str(i),views=900) for i in range(5001))
        submit(s,self.batch(*rows))
        v=s.request("state")
        self.assertEqual((v["total"],len(v["rows"]),v["rows"][0]["lift"]),(5005,5000,4))
        ids=set(r["id"] for r in v["rows"])
        for i in v["rows"][0]["peers"]:
            self.assertNotIn(i,ids)
            self.assertEqual(s.request("call",dict(**s.request("token"),name="get_evidence",arguments=dict(id=i)))["items"][0]["views"],100)
        def page(n):return s.request("call",dict(**s.request("token"),name="research",arguments=dict(offset=n,limit=2)))
        self.assertNotEqual(page(0)["items"],page(page(0)["next_offset"])["items"])
