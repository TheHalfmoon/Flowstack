"""Operator-only withdrawal policy for one SQLite profile, independent of backups."""
from ledger import digest,require,plain,events
import uuid

def init(c):
    c.execute("CREATE TABLE IF NOT EXISTS active_source(subject TEXT PRIMARY KEY)")
    c.execute("CREATE TABLE IF NOT EXISTS withdrawals(kind TEXT, subject TEXT, PRIMARY KEY(kind,subject))")

    c.execute("CREATE TABLE IF NOT EXISTS restoration(child TEXT, parent TEXT, PRIMARY KEY(child,parent))")
    c.execute("CREATE INDEX IF NOT EXISTS restored_parent ON restoration(parent)")
    c.execute("CREATE TABLE IF NOT EXISTS legacy_version(owner TEXT, subject TEXT, PRIMARY KEY(owner,subject))")
    c.execute("CREATE INDEX IF NOT EXISTS legacy_subject ON legacy_version(subject)")

def edge(c,identity,source):
    c.execute("INSERT OR IGNORE INTO restoration VALUES(?,?)",(digest(identity),source))

def remember(c,identity,data):
    if not data.get("history") and (data["rows"] or any(data["settings"].values()) or data.get("journal")):
        c.execute("INSERT OR IGNORE INTO legacy_version VALUES(?,?)",(digest(identity),digest(data)))

def handle(account):
    return account.strip().lstrip("@").strip().casefold()

def instagram(row):
    if row.get("platform","").strip().casefold() not in ("instagram","instagram ads","ig","reels"):return None
    return digest(["instagram",handle(row["account"])])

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
    require(account is None if whole else isinstance(account,str) and plain(account.strip(),128) and handle(account),"Choose one account")
    target=None if whole else digest(["instagram",handle(account)])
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
    new_identity=uuid.uuid4().hex
    remember(c,identity,data)
    for subject, in c.execute("SELECT subject FROM active_source"):edge(c,identity,subject)
    if whole:
        # Follow recorded restores in both directions, including earlier siblings.
        c.execute("""WITH RECURSIVE family(id) AS (
            SELECT ? UNION SELECT child FROM restoration JOIN family ON parent=family.id
            UNION SELECT parent FROM restoration JOIN family ON child=family.id
        ) INSERT OR IGNORE INTO withdrawals SELECT 'profile',id FROM family""",(digest(identity),))
        c.execute("""INSERT OR IGNORE INTO withdrawals SELECT 'snapshot',l.subject FROM legacy_version l
                     JOIN withdrawals w ON w.kind='profile' AND w.subject=l.owner""")
        c.execute("DELETE FROM active_source")
        if not history:deny(c,"snapshot",digest(data))
        c.execute("DELETE FROM observations")
        clean=blank()
    else:
        edge(c,new_identity,digest(identity))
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
    c.execute("UPDATE desk SET identity=?,rev=rev+1,document=? WHERE id=1",(new_identity,encode(clean)))
    return dict(details,removed=True)
