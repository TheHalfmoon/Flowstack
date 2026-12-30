"""Operator-only withdrawal policy for one SQLite profile, independent of backups."""
from ledger import digest,require,plain,events
import uuid

def init(c):
    c.execute("CREATE TABLE IF NOT EXISTS active_source(subject TEXT PRIMARY KEY)")
    c.execute("CREATE TABLE IF NOT EXISTS withdrawals(kind TEXT, subject TEXT, PRIMARY KEY(kind,subject))")

def instagram(row):
    if row.get("platform","").strip().casefold() not in ("instagram","instagram ads","ig","reels"):return None
    return digest(["instagram",row["account"].casefold().lstrip("@")])

def deny(c,kind,subject):
    c.execute("INSERT OR IGNORE INTO withdrawals VALUES(?,?)",(kind,subject))

def protected(c,doc):
    blocked=set(c.execute("SELECT kind,subject FROM withdrawals"))
    if not blocked:return
    if "collection" in doc:
        require(("profile",digest(doc["collection"])) not in blocked,"This workspace was withdrawn")
    if "rows" in doc:
        require(("snapshot",digest(doc)) not in blocked,"This legacy backup was withdrawn")
    # A replacement is atomic. Never silently load the allowed subset of a mixed backup.
    for row in doc.get("observations",doc.get("rows",[])):
        if isinstance(row,dict) and isinstance(row.get("account"),str) and isinstance(row.get("platform"),str):
            require(("instagram",instagram(row)) not in blocked,"Import includes a withdrawn account")

def remove(c,data,identity,revision,args):
    from storage import blank
    scope=args.get("scope")
    require(scope in ("workspace","instagram"),"Choose workspace or instagram")
    account=args.get("account")
    whole=scope=="workspace"
    require(account is None if whole else plain(account,128) and account.lstrip("@"),"Choose one account")
    target=None if whole else digest(["instagram",account.casefold().lstrip("@")])
    history=data.get("history",False)
    readable=events(c) if history else data["rows"]
    affected=sum(1 for r in readable if whole or instagram(r)==target)
    require(whole or affected>0,"Account has no observations")
    receipt=digest([identity,revision,scope,target,affected])
    details=dict(scope=scope,affected=affected,receipt=receipt,remote_media_changed=False,
                 clears_all_profile_settings_and_editions=True,external_backups_unchanged=True,
                 separate_media_and_provider_caches_unchanged=True)
    if args.get("confirm") is not True:return dict(details,removed=False)
    require(args.get("receipt")==receipt,"Preview the exact removal first")
    if whole:
        deny(c,"profile",digest(identity))
        for subject, in c.execute("SELECT subject FROM active_source"):deny(c,"profile",subject)
        c.execute("DELETE FROM active_source")
        if not history:deny(c,"snapshot",digest(data))
        c.execute("DELETE FROM observations")
        clean=blank()
    else:
        deny(c,"instagram",target)
        clean=blank()
        clean["demo"]=data["demo"]
        if history:
            # Separate cursors allow streaming without an unbounded list of IDs.
            import json
            c.create_function("withdraw_match",1,lambda s:int(instagram(json.loads(s))==target))
            c.execute("DELETE FROM observations WHERE withdraw_match(event)=1")
            clean["history"]=True
        else:clean["rows"]=[x for x in data["rows"] if instagram(x)!=target]
    c.execute("DELETE FROM write_receipts")
    from engine import encode
    c.execute("UPDATE desk SET identity=?,rev=rev+1,document=? WHERE id=1",(uuid.uuid4().hex,encode(clean)))
    return dict(details,removed=True)
