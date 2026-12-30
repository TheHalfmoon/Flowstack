"""Exercise only disposable profiles on an operator-supplied Postral build."""
import sys,json,tempfile,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import postral as p
from sample import demo
from engine import Store

def run(exe):
    with tempfile.TemporaryDirectory() as temp:
        db=str(Path(temp).resolve()/"postral.db")
        owner=lambda **req:p.owner(exe,db,req)
        brand=owner(op="brand",name="Flowstack test")["id"]
        store=Store(Path(temp)/"f.db",examples=True)
        states=[]
        for a in ["x","threads"]:
            args=dict(id=demo()[0]["id"],postral_brand=brand,account=a,body="نسخة تجريبية · test "+a)
            v=store.request("call",dict(name="create_postral_draft",arguments=args,**store.request("token")))
            prop=v["items"][0]
            try:p.transfer(prop,exe,db,False)
            except ValueError:pass
            else:raise AssertionError("No approval")
            before=owner(op="snapshot",brand=brand)
            assert len(before["posts"])==len(states)
            first=p.transfer(v,exe,db,True)
            assert p.transfer(v,exe,db,True)==first
            states.append(first["state"])
            assert first["rev"]==1
            prop["draft"]["body"]="changed"
            try:p.transfer(prop,exe,db,True)
            except ValueError:pass
            else:raise AssertionError("Conflicting reuse")
        snap=owner(op="snapshot",brand=brand)
        assert len(snap["posts"])==2 and all(x["state"]=="draft" and x["at"]==0 for x in snap["posts"])
        return dict(contract="owner-json/v1",binary=hashlib.sha256(Path(exe).read_bytes()).hexdigest(),drafts=states,
                    requires_approval=True,idempotent=True,conflict_rejected=True,scheduled=0)
if __name__=="__main__":print(json.dumps(run(sys.argv[1]),indent=2))
