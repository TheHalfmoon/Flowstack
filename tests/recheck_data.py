"""Run from frozen Flowstack-V2 checkout. Pass a permitted chart cache as the first argument."""
from pathlib import Path
import hashlib,json,sys,subprocess,tempfile,platform,datetime
from importlib.util import spec_from_file_location,module_from_spec
ROOT=Path.cwd().resolve()
sys.path[:0]=[str(ROOT),str(ROOT/"tests")]
import engine,ledger,connectors,cli
from report import render
from argparse import Namespace
def h(file):return hashlib.sha256(file.read_bytes()).hexdigest()
def run(cache):
    summary={}
    originals=ROOT/"docs/flowstack/v2/providers"
    with tempfile.TemporaryDirectory() as raw:
        temp=Path(raw)
        for kind in ["chart","synthetic"]:
            args=[sys.executable,"-B","tests/founder_eval/adapter.py",kind,"--output",str(temp/kind)]
            if kind=="chart":args.extend(["--cache",str(cache)])
            subprocess.run(args,check=True,capture_output=True)
            result=json.loads((temp/kind/"result.json").read_bytes())
            saved=json.loads((originals/kind/"result.json").read_bytes())
            for k in ["candidate","comparator"]:assert saved[k]==result[k]
            matched=[]
            for file in (temp/kind).glob("*.csv"):
                assert h(file)==h(originals/kind/file.name),file.name
                matched.append(file.name)
            assert len(matched)>=3
            summary[kind]={"matched":sorted(matched),"candidate":{k:v for k,v in result["candidate"].items() if type(v) in (int,float)}}
        export=temp/"import.json"
        subprocess.run([sys.executable,"-B","connectors.py","export","--cache",str(cache),"--output",str(export),"--approve"],capture_output=True,check=True)
        db=engine.Store(temp/"fresh.db")
        packet=dict(**db.request("token"),**cli.packet(export))
        preview=db.request("preview",packet)
        assert preview["accepted"]==2839 and not preview["rejected"]
        db.request("ingest",dict(**packet,receipt=preview["receipt"],confirm=True))
        v=db.request("state")
        assert not v["demo"] and v["mode"]=="legacy"
        def call(name,**args):return db.request("call",dict(name=name,arguments=args,**db.request("token")))
        ids={r["id"] for r in v["rows"]}
        sample=call("market",brand="NBC News",sort="views",limit=5)
        assert sample["items"] and set(sample["evidence"])<=ids
        summary["historical_workspace"]=dict(rows=v["total"],source="US chart v115",as_of=v["as_of"],accounts=len(v["creators"]),mode=v["mode"],rejected=len(preview["rejected"]),input_sha256=h(export),example_views=sample["items"][0]["views"])
        for lang in ("en","ar"):
            for kind in ("markdown","html"):
                r=call("export_report",language=lang,format=kind)
                assert r["items"][0]["body"] and set(r["evidence"])<=ids
        assert call("index",group="month")["items"]
        summary["four_weekly_exports_checked"]=True
    summary["runtime"]=platform.platform()
    return summary
if __name__=="__main__":
    result=run(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(result,indent=2),encoding="utf8")
    print(result["historical_workspace"])
