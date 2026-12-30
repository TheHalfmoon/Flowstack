"""Strict transport, immutable observation history, and time-aware scoring."""
import base64, csv, datetime as dt, hashlib, io, json, re
from collections import defaultdict
from statistics import median
from urllib.parse import urlsplit

MAX_UPLOAD = 32 * 1024 * 1024
REQUIRED = set("platform account id brand kind hook topic format published_at observed_at views source url".split())
COUNTS = {"views","likes","shares","replies","saves","impressions","clicks"}
OPTIONAL = (COUNTS-{"views"}) | {"visual","review","comments","caption","landing","cta","offer","product","text","audio","language","campaign","active"}
DIMENSIONS={"brand_id","category_id","niche_id","category","niche","canonical_id","media_type",
            "format_id","format_version","attribution","google_status"}
OPTIONAL |= DIMENSIONS | {"retired","attribution_source"}
STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:Z|[+-](?:0\d|1\d|2[0-3]):[0-5]\d)")

def require(ok,reason):
    if not ok: raise ValueError(reason)

def dumps(v):
    return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)

def digest(v):
    return hashlib.sha256(dumps(v).encode()).hexdigest()

def decode(raw):
    def unique(pairs):
        obj=dict(pairs)
        require(len(obj)==len(pairs),"Duplicate JSON key")
        return obj
    def invalid(x):raise ValueError("Non-finite number")
    return json.loads(raw.decode("utf-8-sig"),object_pairs_hook=unique,parse_constant=invalid)

def stamp(s):
    require(isinstance(s,str) and STAMP.fullmatch(s),"Use whole seconds and an explicit UTC offset")
    return dt.datetime.fromisoformat(s.replace("Z","+00:00")).astimezone(dt.timezone.utc).isoformat().replace("+00:00","Z")

def plain(v,n):
    return isinstance(v,str) and 0<len(v)<=n and v.strip()==v and not re.search(r"[\x00-\x08\x0b-\x1f\ud800-\udfff]",v)

def normalize(raw,table=False):
    require(isinstance(raw,dict) and REQUIRED<=raw.keys() and raw.keys()<=REQUIRED|OPTIONAL,"Unknown or missing fields")
    x=dict(raw)
    if table:
        x={k:v for k,v in x.items() if k in REQUIRED or v!=""}
        for k in COUNTS & x.keys():
            if x[k]=="" and k=="views":x[k]=None
            else:
                require(isinstance(x[k],str) and re.fullmatch("[0-9]{1,16}",x[k]),"Invalid "+k)
                x[k]=int(x[k])
        if x["published_at"]=="":x["published_at"]=None
        for k in {"comments","active","retired"} & x.keys():x[k]=decode(x[k].encode())
    require(x["kind"] in ("video","image","carousel","ad","text"),"Invalid kind")
    ad=x["kind"]=="ad"
    for k in x.keys()-COUNTS-{"observed_at","published_at","comments","active","retired"}:
        require(plain(x[k],128 if k in ("id","platform","account","brand","topic","format","language","campaign") else 2048),"Invalid "+k)
    for k in DIMENSIONS & x.keys():require(plain(x[k],128),"Invalid "+k)
    for k in ("category","niche"):
        require(k+"_id" not in x or k in x,"Missing "+k+" label")
    require(("format_id" in x)==("format_version" in x),"Use a versioned format ID")
    if "retired" in x:require(type(x["retired"]) is bool and "format_id" in x,"Invalid retirement")
    if "attribution" in x:
        require(x["attribution"] in ("official","partner","uncertain"),"Invalid attribution")
        if x["attribution"]=="official":require("attribution_source" in x,"Cite attribution")
    if "media_type" in x:
        allowed={"carousel":{"carousel"},"photo_sequence":{"image","carousel"},"reel":{"video"}}
        require(x["kind"] in allowed.get(x["media_type"],set()),"Contradictory media type")
    if "google_status" in x:
        require(ad and x["platform"].casefold() in ("google","google ads")
                and x["google_status"] in ("ENABLED","PAUSED","REMOVED"),"Invalid Google status")
    for k in ("url","source","landing","attribution_source"):
        if k not in x:continue
        u=urlsplit(x[k])
        require(u.scheme=="https" and u.hostname and u.port!=0 and "@" not in u.netloc and not re.search(r"[\s\\]",x[k]),"Use plain HTTPS "+k)
    for k in x.keys() & COUNTS:
        require((ad and k=="views" and x[k] is None) or (type(x[k]) is int and 0<=x[k]<=2**53-1),"Invalid "+k)
    if "active" in x:require(type(x["active"]) is bool,"Invalid active")
    comments=x.get("comments",[])
    require(isinstance(comments,list) and len(comments)<=100 and all(plain(t,2000) for t in comments),"Invalid comments")
    x["observed_at"]=stamp(x["observed_at"])
    if x["published_at"] is not None or not ad:
        x["published_at"]=stamp(x["published_at"])
        require(x["observed_at"]>=x["published_at"],"Publication after observation")
    return x

def payload(p):
    raw=base64.b64decode(p.get("bytes",""),validate=True)
    require(0<len(raw)<=MAX_UPLOAD,"Expected 1 byte to 32 MiB")
    fmt=p.get("format","json")
    require(fmt in ("json","csv"),"Expected json or csv")
    if fmt=="csv":
        reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True)
        fields=reader.fieldnames or []
        require(len(set(fields))==len(fields) and REQUIRED<=set(fields)<=REQUIRED|OPTIONAL,"Invalid or duplicate CSV columns")
        try:doc=dict(schema="flowstack/2",observations=list(reader))
        except csv.Error as e:raise ValueError("Malformed CSV") from e
    else:doc=decode(raw)
    require(isinstance(doc,dict),"Expected a document")
    return doc,fmt=="csv",digest([p["collection"],p["revision"],fmt,hashlib.sha256(raw).hexdigest()])

def init(c):
    c.execute("""CREATE TABLE IF NOT EXISTS observations(
    ref TEXT PRIMARY KEY, item TEXT NOT NULL, observed TEXT NOT NULL,
    seq INTEGER NOT NULL, facts TEXT NOT NULL, event TEXT NOT NULL,
    UNIQUE(item,observed))""")
    c.execute("CREATE INDEX IF NOT EXISTS arrived ON observations(seq)")

def item_key(x):
    return "p_"+digest([x["platform"],x["account"],x["id"]])

def reference(x):
    return "o_"+digest([item_key(x),x["observed_at"]])

def ingest(c,doc,table=False):
    restoring=doc.get("schema")=="flowstack/backup-2"
    require(restoring or doc.get("schema")=="flowstack/2","Unknown version")
    fields={"schema","observations","sequences","settings","demo","revision","collection"} if restoring else {"schema","observations"}
    require(set(doc)==fields and isinstance(doc["observations"],list),"Invalid envelope")
    rows=doc["observations"]
    if restoring:
        require(type(doc["revision"]) is int and doc["revision"]>=1 and plain(doc["collection"],128) and type(doc["demo"]) is bool,"Invalid backup header")
        require(isinstance(doc["sequences"],list) and len(doc["sequences"])==len(rows),"Invalid sequence list")
        c.execute("DELETE FROM observations")
    seq=c.execute("SELECT coalesce(max(seq),0)+1 FROM observations").fetchone()[0]
    origins=set()
    rejected=[]; added=dupes=0
    for i,r in enumerate(rows):
        try:
            x=normalize(r,table)
            ver=doc["sequences"][i] if restoring else seq
            require(type(ver) is int and 0<ver<2**63,"Invalid sequence")
            item=item_key(x); ref="o_"+digest([item,x["observed_at"]]); event=dumps(x)
            stable=[x[k] for k in ("kind","brand","published_at","url")]
            if "brand_id" in x:stable.append(x["brand_id"])
            facts=digest(stable)
            old=c.execute("SELECT facts FROM observations WHERE item=? LIMIT 1",(item,)).fetchone()
            require(not old or facts==old[0],"Conflicting post facts")
            prev=c.execute("SELECT event FROM observations WHERE ref=?",(ref,)).fetchone() if old else None
            if prev:
                require(prev[0]==event and not restoring,"Conflicting or repeated backup observation")
                dupes+=1
                continue
            c.execute("INSERT INTO observations VALUES(?,?,?,?,?,?)",(ref,item,x["observed_at"],ver,facts,event))
            origins.add(urlsplit(x["source"]).hostname.endswith(".example"))
            added+=1
        except (TypeError,ValueError,OverflowError,AttributeError) as exc:
            if restoring:raise ValueError(f"Bad backup row {i+1}: {exc}") from exc
            rejected.append(dict(row=i+1,reason=str(exc)))
    require(len(origins)<=1,"Separate fictional .example and live sources")
    return dict(_fictional=True in origins,mode="restore" if restoring else "append",accepted=added,duplicates=dupes,rejected=rejected,sequence=seq if added and not restoring else c.execute("SELECT coalesce(max(seq),0) FROM observations").fetchone()[0])

def events(c,sequence=None,cutoff=None):
    for text, in c.execute("SELECT event FROM observations WHERE seq<=? AND observed<=? ORDER BY rowid",
                           (sequence if sequence is not None else 2**63-1,(cutoff+"T23:59:59Z") if cutoff else "Z")):
        yield json.loads(text)

def ordered_events(c,sequence=None,cutoff=None):
    """Replay using SQLite's sorter without retaining a second decoded collection."""
    import sqlite3
    try:
        c.execute("SELECT json_extract('{}', '$.id')")
    except sqlite3.OperationalError:
        for x in sorted(events(c,sequence,cutoff),key=chronology):
            yield x,item_key(x),reference(x)
        return
    bounds=(sequence if sequence is not None else 2**63-1, cutoff+"T23:59:59Z" if cutoff else "Z")
    query="""SELECT event,item,ref FROM observations WHERE seq<=? AND observed<=?
             ORDER BY observed, json_extract(event,'$.platform') COLLATE BINARY,
             json_extract(event,'$.account') COLLATE BINARY, json_extract(event,'$.id') COLLATE BINARY"""
    for text,item,ref in c.execute(query,bounds):
        yield json.loads(text),item,ref

def chronology(x):
    return x["observed_at"],x["platform"],x["account"],x["id"]

def backup(c,data,rev,identity):
    obs=[];sequences=[]
    for event,seq in c.execute("SELECT event,seq FROM observations ORDER BY rowid"):
        obs.append(json.loads(event));sequences.append(seq)
    return dict(schema="flowstack/backup-2",observations=obs,sequences=sequences,settings=data["settings"],demo=data["demo"],revision=rev,collection=identity)

def exact_median_twice(values):
    a=sorted(values)
    n=len(a)
    return a[n//2]+a[(n-1)//2]

def project(events,archive=None,*,ordered=False):
    """Chronological replay. The first measurement in each elapsed day enters history once."""
    from engine import ranked,question,label
    histories=defaultdict(dict); latest={};first={};seen=set()
    stream=events if ordered else ((r,item_key(r),reference(r)) for r in sorted(events,key=chronology))
    cached={}
    for x,item,ref in stream:
        at=x["observed_at"]
        first_date,first_id=first.setdefault(item,(at[:10],ref))
        start=x["published_at"]
        pub=start[:10] if start else first_date
        age=(dt.datetime.fromisoformat(at.replace("Z","+00:00"))-dt.datetime.fromisoformat(start.replace("Z","+00:00"))).days if start else None
        key=tuple(x[k] for k in ("platform","brand","account","kind"))+(age,x.get("brand_id"))
        days=histories[key]
        prior=sorted(d for d in days if d<pub)[-12:]
        # Within a dense publication day, evidence is identical until a prior day changes.
        # Keep one snapshot per cohort. A late append changes its (date,length) signature.
        signature=tuple((d,len(days[d])) for d in prior)
        if key in cached and cached[key][0]==signature:
            _,peers,denom=cached[key]
        else:
            peers=[pid for d in prior for pid,_ in days[d]]
            denom=exact_median_twice(exact_median_twice(v for _,v in days[d]) for d in prior) if len(prior)>=3 else None
            cached[key]=(signature,peers,denom)
        v=x["views"]; hook=x["hook"]
        sig=[dict(text=s,label=label(s),source="comment") for s in x.get("comments",[])]
        if x.get("review"):sig.append(dict(text=x["review"],label=label(x["review"]),source="review"))
        prev=latest.get(item)
        delta=v-prev["views"] if prev and v is not None and prev["views"] is not None else None
        elapsed=(dt.datetime.fromisoformat(at.replace("Z","+00:00"))-dt.datetime.fromisoformat(prev["observed_at"].replace("Z","+00:00"))).total_seconds() if prev else None
        velocity=round(delta*3600/elapsed,5) if delta is not None and elapsed else None
        r={"visual":"","comments":[],"review":"",**x,"id":ref,"raw_id":x["id"],"item_id":item,
           "date":pub,"last_seen":at[:10],"first_seen":first_date,"first_id":first_id,"age_day":age,
           "days":1+(dt.date.fromisoformat(at[:10])-dt.date.fromisoformat(pub)).days,
           "family":"question" if question(hook) else "number" if re.search(r"\d",hook) else "direct",
           "baseline":denom/4 if denom is not None else None,"baseline_quarters":denom,
           "outlier":bool(denom and v is not None and 4*v>=3*denom),
           "lift":round(4*v/denom,4) if denom and v is not None else None,
           "peers":peers,"prior_days":len(prior),"signals":sig,"velocity":velocity,
           "previous_id":prev["id"] if prev else None,"delta_views":delta}
        latest[item]=r
        if archive is not None:archive[ref]=r
        if v is not None and age is not None and (item,age) not in seen:
            seen.add((item,age))
            days.setdefault(pub,[]).append((ref,v))
            if len(days)>14:del days[min(days)]
    return sorted(latest.values(),key=ranked)
