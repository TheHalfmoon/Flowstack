"""SQLite transaction boundaries. No service session shares a connection."""
from contextlib import closing
import json,sqlite3,uuid
from urllib.parse import urlsplit
import ledger,journal,withdrawal

def blank():
    from engine import validate
    return validate(dict(rows=[]))

class Store:
    def __init__(self,file,*,examples=False):
        from engine import encode,validate,demo
        self.file=str(file)
        with closing(sqlite3.connect(self.file,timeout=15)) as c,c:
            c.execute("BEGIN IMMEDIATE")
            c.execute("CREATE TABLE IF NOT EXISTS desk(id INTEGER PRIMARY KEY CHECK(id=1), rev INTEGER, identity TEXT, document TEXT)")
            c.execute("""CREATE TABLE IF NOT EXISTS write_receipts(
                request_id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, revision INTEGER UNIQUE NOT NULL)""")
            ledger.init(c)
            withdrawal.init(c)
            data=validate(dict(rows=demo(),demo=True)) if examples else blank()
            c.execute("INSERT OR IGNORE INTO desk VALUES(1,1,?,?)",(uuid.uuid4().hex,encode(data)))

    def request(self,route,payload=None):
        from engine import validate,encode,Conflict,require,state,operate,mutates,check,demo,day
        p={} if payload is None else payload
        require(isinstance(p,dict),"Expected object")
        name=p.get("name");args=p.get("arguments",{})
        write=route in ("removal","replace","demo","preview","ingest","restore_file")
        if route=="call":
            check(name,args)
            write=mutates(name,args)
        with closing(sqlite3.connect(self.file,timeout=15)) as c,c:
            c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            rev,identity,doc=c.execute("SELECT rev,identity,document FROM desk").fetchone()
            if route=="version":return rev
            if route=="token":return dict(collection=identity,revision=rev)
            previous_identity=identity
            request_id=p.get("write_id")
            if request_id is not None:
                require(route=="call" and write and p.get("approve") is True,"An approved write is required")
                require(isinstance(request_id,str) and len(request_id)==36 and str(uuid.UUID(request_id))==request_id,
                        "Expected a canonical UUID")
                require(type(p.get("revision")) is int and p.get("collection")==identity and "sequence" not in p,
                        "Expected the original workspace and revision")
                fingerprint=ledger.digest([identity,p["revision"],name,args])
                receipt=c.execute("SELECT fingerprint,revision FROM write_receipts WHERE request_id=?",(request_id,)).fetchone()
                if receipt:
                    if receipt[0]!=fingerprint:raise Conflict("This write ID was already used with other arguments.")
                    # A receipt acknowledges the original commit without replaying private values.
                    return {"items":[{"replayed":True,"committed_revision":receipt[1]}],"evidence":[],"as_of":"unknown"}
            data=json.loads(doc)
            data["settings"].setdefault("records",{})
            data["settings"].setdefault("log",[])
            history=data.get("history",False)
            if route not in ("state","backup") or payload is not None:
                if type(p.get("revision")) is not int or p["revision"]!=rev or p.get("collection",identity)!=identity:
                    raise Conflict("Collection changed. Refresh before continuing.")
            if route=="removal":
                require(p.get("collection")==identity,"Explicit profile required")
                return withdrawal.remove(c,data,identity,rev,p)
            # Record only opaque prior versions. Reads and canceled previews stay read-only.
            if write and route!="preview":withdrawal.remember(c,identity,data)
            incoming_snapshot=None
            if route=="backup":
                result=ledger.backup(c,data,rev,identity) if history else data
                if "journal" in data:result["journal"]=data["journal"]
                return result
            if route in ("state","call","report"):
                if route=="call" and write:require(p.get("approve") is True,"Explicit approval required")
                archive=None if route=="state" or (route=="call" and name=="compare") else {}
                sequence=p.get("sequence")
                if sequence is not None:require(type(sequence) is int and sequence>0 and not write and history,"Invalid replay")
                cutoff=args.get("through") if name=="history" else args.get("as_of")
                if cutoff is not None:day(cutoff)
                rows=ledger.project(ledger.ordered_events(c,sequence,cutoff),archive,ordered=True) if history else None
                if cutoff and not history:data["rows"]=[x for x in data["rows"] if x["date"]<=cutoff and x.get("last_seen",x["date"])<=cutoff]
                if history and route=="call" and name=="compare":
                    view=dict(settings=data["settings"],rows=rows,as_of=max((x["last_seen"] for x in rows),default="unknown"))
                    return operate(view,name,args)
                v=state(data,rev,identity,rows)
                v["total"]=len(v["rows"])
                v["mode"]="history" if history else "legacy" if data["rows"] else "empty"
                if history:v["sequence"]=c.execute("SELECT coalesce(max(seq),0) FROM observations").fetchone()[0] if sequence is None else sequence
                if route=="state":
                    v["rows"]=v["rows"][:5000]
                    return v
                v["_archive"]=archive
                if route=="report":return v
                if name in ("archive_month","report_editions","watch_alerts","review_delivery","simulate_delivery"):
                    require(sequence is None,"An edition has its own citation")
                    v["_journal"]=data.get("journal",journal.empty())
                result=operate(v,name,args)
                if write and "_journal" in v:data["journal"]=journal.validate(v["_journal"])
                if not write:return result
                validate({k:data[k] for k in ("rows","settings","demo")})
            elif route in ("replace","demo"):
                require(p.get("confirm") is True,"Confirm replacement")
                incoming=p.get("data") if route=="replace" else dict(rows=demo(),demo=True)
                require(isinstance(incoming,dict),"Invalid replacement")
                withdrawal.protected(c,incoming)
                if route=="replace":incoming_snapshot=ledger.digest(incoming)
                data=validate({k:v for k,v in incoming.items() if k!="journal"})
                if "journal" in incoming:data["journal"]=journal.validate(incoming["journal"])
                c.execute("DELETE FROM observations")
                identity=uuid.uuid4().hex
                result=dict(ok=True)
            elif route in ("preview","ingest","restore_file"):

                require("collection" in p,"Workspace identity required")
                if route=="restore_file":
                    require(p.get("confirm") is True and data["rows"]==[] and not history and rev==1,"Restore into a new database")
                    obj,table,receipt=p.get("backup"),False,None
                    require(isinstance(obj,dict) and obj.get("schema")=="flowstack/backup-2","Expected a versioned history backup")
                else:obj,table,receipt=ledger.payload(p)
                if route=="ingest":
                    require(p.get("confirm") is True and p.get("receipt")==receipt,"Recheck file and approval")
                require(isinstance(obj,dict),"Invalid input")
                withdrawal.protected(c,obj)
                if "schema" not in obj:incoming_snapshot=ledger.digest(obj)
                extra=None
                if "journal" in obj:
                    require("schema" not in obj or obj["schema"]=="flowstack/backup-2","Journal belongs to a backup")
                    extra=journal.validate(obj["journal"])
                    obj={k:v for k,v in obj.items() if k!="journal"}
                if "schema" not in obj:
                    data=validate(obj)
                    c.execute("DELETE FROM observations")
                    result=dict(mode="replace",accepted=len(data["rows"]),duplicates=0,rejected=[])
                    identity=uuid.uuid4().hex
                else:
                    restoring=obj["schema"]=="flowstack/backup-2"
                    if not restoring and not history and data["rows"]:
                        require(p.get("new_history") is True,"Legacy data present. Back up and choose a new history.")
                        data=blank()
                        identity=uuid.uuid4().hex
                    result=ledger.ingest(c,obj,table)
                    if restoring:
                        data=validate(dict(rows=[],settings=obj["settings"],demo=obj["demo"]))
                        identity=uuid.uuid4().hex
                    data["history"]=True
                    if result["accepted"]:
                        fictional=result.pop("_fictional")
                        if not restoring and history:
                            require(fictional==data["demo"],"Demo and live observations require separate profiles")
                        data["demo"]=data["demo"] or fictional
                    else:result.pop("_fictional",None)
                if extra is not None:data["journal"]=extra
                result["receipt"]=receipt
                if route=="preview" or (result["mode"]=="append" and not result["accepted"]):
                    c.rollback()
                    return result
            else:raise ValueError("Unknown route")
            if identity!=previous_identity:
                c.execute("DELETE FROM write_receipts")
                c.execute("DELETE FROM active_source")
                if route in ("ingest","restore_file") and obj.get("schema")=="flowstack/backup-2":
                    withdrawal.edge(c,identity,ledger.digest(obj["collection"]))
                    c.execute("INSERT INTO active_source VALUES(?)",(ledger.digest(obj["collection"]),))
                elif incoming_snapshot:
                    for owner, in c.execute("SELECT owner FROM legacy_version WHERE subject=?",(incoming_snapshot,)):
                        withdrawal.edge(c,identity,owner)
            if request_id is not None:
                c.execute("INSERT INTO write_receipts VALUES(?,?,?)",(request_id,fingerprint,rev+1))
                c.execute("DELETE FROM write_receipts WHERE revision<=?",(rev+1-1024,))
            c.execute("UPDATE desk SET rev=rev+1,identity=?,document=? WHERE id=1 AND rev=?",(identity,encode(data),rev))
            return result
