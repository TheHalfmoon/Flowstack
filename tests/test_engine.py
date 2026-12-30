import sys,unittest,tempfile,threading,subprocess,json,urllib.request,urllib.error,copy,random
from pathlib import Path
from engine import Store,HERE,TOOLS,SCHEMAS,Conflict,operate,mutates,validate,enrich,norm,label,relevance,patterns,creators
from app import serve,Protocol
from sample import demo

class Flow(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db=Path(tmp.name)/"qa.sqlite"
        self.s=Store(self.db,examples=True)
    def op(self,name,**a):
        return self.s.request("call",dict(name=name,arguments=a,approve=True,revision=self.s.request("version")))
    def replace(self,rows):
        return self.s.request("replace",dict(revision=self.s.request("version"),confirm=True,data=dict(rows=rows)))
    def test_ground_truth(self):
        state=self.s.request("state");r=state["rows"][0]
        self.assertEqual((len(state["rows"]),r["id"],r["baseline"],r["lift"]),(66,"P1-10",1480,11.0811))
        self.assertEqual([x["id"] for x in self.op("leaders")["items"]],["P1-10","P2-10","P5-10","P4-10"])
        self.assertEqual([(x["current"],x["prior"],x["score"]) for x in state["trends"]],[(11,10,.2511),(9,12,-.757)])
        self.assertTrue(all(z["saturation"]==.5 for z in state["trends"]))
        self.assertEqual(state["briefing"][0]["id"],"P1-10")
        self.assertEqual(self.op("research",entity="ads",min_ad_days=24)["items"][0]["days"],25)
        self.assertEqual(self.op("research",topic="unknown")["items"],[])
        self.assertEqual(self.op("research",platform="Reels",brand="Daybreak",limit=1)["items"][0]["baseline"],1480)
    def test_future_and_ties(self):
        rows=demo()[:4];rows.append(dict(rows[3],id="other",views=4000000))
        before=enrich(rows)
        self.assertEqual([r["baseline"] for r in before[:2]],[1270,1270])
        self.assertIsNone(before[-1]["lift"])
        random.Random(232).shuffle(rows)
        self.assertEqual(before,enrich(rows))
        self.assertEqual(enrich(rows+[dict(rows[0],id="new",date="2026-12-31")])[0]["baseline"],1270)
        for x in rows:x["views"]=0
        self.assertTrue(all(x["lift"] is None for x in enrich(rows)))
    def test_backup_recovery(self):
        self.op("memory",action="save",key="audience",value="قهوة")
        self.op("feedback",message="One more sample")
        self.op("watch",action="add",brand="Daybreak")
        old=self.s.request("backup")
        self.replace([])
        self.assertFalse(self.s.request("state")["settings"]["watch"])
        self.assertFalse(self.op("briefing")["items"])
        self.assertEqual(self.op("post",post_id="P1-10")["items"],[])
        self.s.request("replace",dict(revision=self.s.request("version"),confirm=True,data=old))
        self.assertEqual(old,Store(self.db).request("backup"))
    def test_reject_batch(self):
        x=demo()[0];rev=self.s.request("version")
        for rows in [[x,x],[dict(x,views=-1)],[dict(x,views=True)],[dict(x,date="2026-02-30")],
                     [dict(x,last_seen="2025-01-01")],[dict(x,source="file:///tmp/x")],[dict(x,kind="odd")],
                     [dict(x,comments="untrusted")],[dict(x,id="x",extra=12)],[x]*5001,[dict(x,review="a"*1900)]*2500]:
            with self.assertRaises(ValueError):self.replace(rows)
        with self.assertRaises(ValueError):self.s.request("demo",dict(revision=rev))
        self.assertEqual(rev,self.s.request("version"))
        self.assertEqual(len(self.s.request("backup")["rows"]),66)
    def test_arabic(self):
        cases=[("غالي جدًا","objection"),("كم السعر؟","purchase"),("من وين أشتريه؟","purchase"),
               ("هل يشتغل؟","question"),("لا أريد الشراء","objection"),("صباح الخير","other"),
               ("Too expensive","objection"),("Where can I buy?","purchase"),("Does this work?","question"),("Hello","other")]
        self.assertEqual([label(s) for s,_ in cases],[expected for _,expected in cases])
        self.assertEqual(norm("إضَافَة"),norm("اضافة"))
        self.assertEqual(relevance("إضافة الماء","اضافة"),1)
        row=dict(demo()[0],comments=["كم السِّعر؟"])
        self.replace([row]);self.assertEqual(self.op("audience")["items"][0]["text"],row["comments"][0])
        self.assertEqual(self.op("creators")["items"][0]["score"],.66667)
    def test_watch_bias(self):
        for _ in range(2):self.op("watch",action="add",brand="Northline")
        self.assertEqual(len(self.op("watch",action="list")["items"]),1)
        self.assertTrue(all(x["brand"]=="Northline" for x in self.op("briefing")["items"]))
        self.op("memory",action="save",key="audience",value="Travel")
        self.assertEqual(self.op("briefing")["items"][0]["id"],"P5-10")
        self.op("outcome",format="Comparison",status="tested")
        self.assertEqual(self.op("briefing")["items"][0]["id"],"P5-09")
        self.op("watch",action="remove",brand="Northline")
        self.assertFalse(self.op("watch",action="list")["items"])
    def test_stale_session(self):
        client=Protocol(self.s,allow_writes=True);client.dispatch(dict(jsonrpc="2.0",id=1,method="initialize"));client.dispatch(dict(jsonrpc="2.0",method="notifications/initialized"));rev=self.s.request("version")
        self.replace([dict(demo()[0],brand="replacement")])
        arg=dict(name="outcome",arguments=dict(format="Comparison",status="win"))
        with self.assertRaises(Conflict):self.s.request("call",dict(**arg,revision=rev))
        self.assertTrue(client.dispatch(dict(jsonrpc="2.0",method="tools/call",params=arg,id=1))["result"]["isError"])
        self.assertEqual(self.s.request("state")["settings"]["outcomes"],{})
    def test_wrong_arguments(self):
        text="س"*2048
        self.replace([dict(demo()[0],hook=text)])
        self.assertEqual(self.op("hook",hook=text)["items"][0]["hook"],text)
        for addr in ("https://example.com:no/path","https://example.com:65536/"):
            with self.assertRaises(ValueError):self.replace([dict(demo()[0],source=addr)])
        for params in ({},{"name":"post","arguments":1}):
            error=Protocol(self.s).dispatch(dict(id=1,jsonrpc="2.0",method="tools/call",params=params))
            self.assertEqual(error["error"]["code"],-32602)
        for n,a in [("compare",dict(brands=["a"]*6)),("research",dict(limit=101)),("watch",dict(action="add")),
                    ("memory",dict(action="save")),("changes",dict(since="bad")),("post",{}),("absent",{}),
                    ("research",dict(unknown="x")),("research",dict(limit=True)),("research",dict(min_ad_days=1))]:
            with self.assertRaises(ValueError):self.op(n,**a)
    def test_http(self):
        with serve(self.s) as server:
            t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
            try:
                base="http://127.0.0.1:"+str(server.server_port)
                def request(path,data=None,headers=None):
                    req=urllib.request.Request(base+path,data=json.dumps(data).encode() if data is not None else None,
                                               headers={"Content-Type":"application/json",**(headers or {})})
                    with urllib.request.urlopen(req,timeout=10) as r:return json.load(r)
                v=request("/state")
                for lang in ["en","ar"]:
                    with urllib.request.urlopen(base+"/weekly-"+lang+"?rev=1&collection="+v["collection"]) as resp:
                        self.assertIn("attachment",resp.headers["Content-Disposition"])
                        content=resp.read().decode()
                        self.assertIn("P1-10",content)
                        self.assertIn("P1-01",content)
                        self.assertIn(v["collection"],content)
                        self.assertIn('lang="'+lang+'"',content)
                r=request("/call",dict(revision=v["revision"],collection=v["collection"],name="leaders",arguments={}))
                self.assertEqual(r,self.op("leaders"))
                for path,data,h,code in [("/weekly-en?rev=0",None,{},409),("/unknown",None,{},404),("/state",None,{"Host":"outside.test"},403),
                    ("/call",{},{"Origin":"https://outside.test"},403),("/call",{},{"Content-Type":"text/plain"},415),
                    ("/demo",dict(revision=10,confirm=True),{},409),("/demo",dict(revision=1,collection=v["collection"]),{},400)]:
                    with self.assertRaises(urllib.error.HTTPError) as err:request(path,data,h)
                    self.assertEqual(err.exception.code,code)
                    err.exception.close()
            finally:server.shutdown();t.join()

    def test_stdio_workflow(self):
        seq=[("memory",dict(action="read")),("companies",dict(topic="Coffee")),("compare",dict(brands=["Daybreak","Northline"])),
          ("research",dict(topic="Coffee",limit=1)),("post",dict(post_id="P1-10")),("hook",dict(hook=demo()[9]["hook"])),
          ("format",dict(format="Walkthrough")),("audience",{}),("creators",{}),("patterns",{}),("openers",{}),
          ("snapshot",dict(brand="Daybreak")),("leaders",{}),("sprint",dict(product="Travel cup",language="en",budget=24)),
          ("sprint",dict(product="كوب السفر",language="ar",budget=0)),("watch",dict(action="add",brand="Daybreak")),
          ("watch",dict(action="add",brand="Daybreak")),("outcome",dict(format="Comparison",status="tested")),
          ("memory",dict(action="save",key="audience",value="Coffee")),("feedback",dict(message="Saved locally")),
          ("changes",dict(since="2026-12-28")),("briefing",{})]
        def msg(method,params,i):return dict(jsonrpc="2.0",id=i,method=method,params=params)
        messages=[msg("initialize",{"protocolVersion":"2025-06-18"},0),dict(jsonrpc="2.0",method="notifications/initialized"),
          msg("tools/list",{},1),msg("resources/read",dict(uri="flowstack://collection"),2)]
        messages.extend(msg("tools/call",dict(name=n,arguments=a),i+3) for i,(n,a) in enumerate(seq))
        run=subprocess.run([sys.executable,"-B",str(HERE/"app.py"),"--db",str(self.db),"--stdio","--allow-writes"],
            input=b"".join(json.dumps(m).encode()+b"\n" for m in messages),capture_output=True,check=True,timeout=90)
        responses=[json.loads(s)["result"] for s in run.stdout.splitlines()]
        self.assertEqual(len(responses),len(seq)+3)
        self.assertEqual(set(t["name"] for t in responses[1]["tools"]),set(SCHEMAS))
        self.assertTrue({n for n,a in seq}<=set(SCHEMAS))
        self.assertTrue(json.loads(responses[2]["contents"][0]["text"])["demo"])
        known={x["id"] for x in demo()}
        for (n,a),out in zip(seq,responses[3:]):
            self.assertFalse(out["isError"],(n,out))
            r=out["structuredContent"]
            self.assertTrue({"as_of","items","evidence"}<=set(r)<={"as_of","items","evidence","total","next_offset"})
            self.assertLessEqual(set(r["evidence"]),known)
            if n in ("post","hook","format","research","briefing"):self.assertIn("P1-10",r["evidence"])
            if n=="watch":self.assertEqual(len(r["items"]),1)
            if n=="sprint":
                self.assertEqual(len(r["items"][0]["briefs"]),4)
                self.assertTrue(r["evidence"])
                self.assertEqual(r["items"][0]["language"],a["language"])
        self.assertEqual(self.op("watch",action="list")["items"],[{"brand":"Daybreak"}])

if __name__=="__main__":unittest.main()
