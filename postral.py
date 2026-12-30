"""Owner-only v1 transfer. A proposal never authorizes a send."""
import json,re,subprocess,uuid,hashlib
from pathlib import Path
from ledger import require,dumps

def make(brand,account,body,row):
    draft=dict(op="draft",brand=brand,account=account,body=body,id=str(uuid.uuid4()))
    envelope=dict(schema="flowstack/postral-draft/1",approval="pending",draft=draft,
                  sources=[dict(id=row["id"],url=row.get("url",row["source"]),source=row["source"])])
    verify(envelope)
    return envelope

def verify(obj):
    require(isinstance(obj,dict) and set(obj)=={"schema","approval","draft","sources"} and
            obj["schema"]=="flowstack/postral-draft/1" and obj["approval"]=="pending","Expected a pending v1 proposal")
    draft=obj["draft"]
    require(isinstance(draft,dict) and set(draft)=={"op","id","brand","account","body"} and draft["op"]=="draft","Only drafts accepted")
    require(all(isinstance(draft[k],str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,100}",draft[k]) for k in ("brand","id")),"Invalid Postral identifier")
    require(draft["account"] in ("x","threads") and isinstance(draft["body"],str) and draft["body"].strip() and len(draft["body"])<=2000,"Check account and body")
    require(isinstance(obj["sources"],list) and len(obj["sources"])==1 and isinstance(obj["sources"][0],dict) and
            all(isinstance(obj["sources"][0].get(k),str) and obj["sources"][0][k].startswith("https://") for k in ("url","source")) and
            isinstance(obj["sources"][0].get("id"),str) and obj["sources"][0]["id"],"Evidence missing")

def owner(exe,profile,req):
    require(req["op"] in ("draft","snapshot","brand"),"Unsupported operation")
    require(Path(profile).is_absolute() and Path(exe).is_absolute(),"Absolute CLI and profile paths required")
    try:
        p=subprocess.run([str(exe),"--db",str(profile),"json"],input=dumps(req).encode(),capture_output=True,timeout=20)
    except subprocess.TimeoutExpired as exc:raise ValueError("Postral timeout. Verify state before repeating the same ID.") from exc
    require(p.returncode==0,"Postral rejected the request")
    return json.loads(p.stdout)

def transfer(obj,exe,profile,approved=False):
    if isinstance(obj,dict) and "items" in obj:
        require(len(obj["items"])==1,"Select one proposal")
        obj=obj["items"][0]
    verify(obj)
    require(approved is True,"Explicit draft transfer approval required")
    d=obj["draft"]
    status=owner(exe,profile,dict(op="snapshot",brand=d["brand"]))
    require(any(b["id"]==d["brand"] for b in status["brands"]),"Select an existing Postral brand")
    result=owner(exe,profile,d)
    require(result.get("state")=="draft" and all(d[k]==result.get(k) for k in ("id","brand","account","body")),"Existing draft changed. Inspect it in Postral.")
    return dict(state="draft",id=d["id"],rev=result["rev"],approval="draft creation only",sources=obj["sources"],
                sha256=hashlib.sha256(dumps(obj).encode()).hexdigest())
