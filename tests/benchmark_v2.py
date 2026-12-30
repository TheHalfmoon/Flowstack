"""Fresh-process import and comparison profile. Requires psutil for host telemetry."""
import argparse
import base64
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
BATCH = 10000

def source_files():
    return {p.name:hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (ROOT/name for name in ("engine.py","operations.py","research.py","ledger.py","storage.py","media.py","sample.py","docs/flowstack/deep-rea/mcp-contracts.json"))
            if p.exists()}

def events(i):
    account, index = divmod(i, 25)
    date = dt.date(2025, 1, 1) + dt.timedelta(days=index)
    link = "https://bench.example/" + str(i)
    return dict(platform="Synthetic", account="desk-"+str(account), id=str(i),
                brand=("اختبار", "Workshop")[account % 2], kind="video",
                hook="كيف يعمل؟" if index % 2 else "How does it work?",
                topic="قهوة Coffee", format="demo", published_at=str(date)+"T12:00:00Z",
                observed_at=str(date+dt.timedelta(days=1))+"T12:00:00Z",
                views=4000 if index==24 else 1000, source=link, url=link)

def generate(folder,n):
    for offset in range(0,n,BATCH):
        payload = {"schema":"flowstack/2","observations":[events(i) for i in range(offset,min(offset+BATCH,n))]}
        (folder/f"{offset:07d}.input").write_bytes(json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode())

def trial(folder,start,n):
    import engine
    db = folder/"run.db"
    s = engine.Store(db)
    assert not s.request("state")["rows"]
    ready = time.perf_counter()
    preview,commit=0,0
    size=0
    for path in sorted(folder.glob("*.input")):
        raw = path.read_bytes()
        size += len(raw)
        p = {**s.request("token"), "format":"json","bytes":base64.b64encode(raw).decode()}
        t = time.perf_counter()
        result = s.request("preview", p)
        loaded = time.perf_counter()
        assert not result["rejected"] and not result["duplicates"]
        saved = s.request("ingest", dict(p,confirm=True,receipt=result["receipt"]))
        done = time.perf_counter()
        assert saved["accepted"] == result["accepted"] and saved["accepted"] == min(BATCH,n)
        preview+=loaded-t
        commit+=done-loaded
    ingested = time.perf_counter()
    comp = s.request("call",dict(**s.request("token"),name="compare",arguments={"brands":["اختبار","Workshop"]}))
    encoded = engine.encode(comp).encode()
    endpoint = time.perf_counter()
    assert {x["brand"]:x["posts"] for x in comp["items"]} == {"اختبار":n//2,"Workshop":n//2}
    assert len(set(comp["evidence"]))==n
    # Process lifetime high water, collected after the assertions.
    if sys.platform=="win32":
        import psutil
        peak=psutil.Process().memory_info().peak_wset
    else:
        import resource
        peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=="darwin" else 1024)
    print(json.dumps(dict(cold_start_ms=1000*(ready-start),preview_ms=1000*preview,
          commit_ms=1000*commit,ingest_ms=1000*(ingested-ready),compare_ms=1000*(endpoint-ingested),
          end_to_end_ms=1000*(endpoint-start),ingest_rows_per_sec=n/(ingested-ready),
          end_to_end_rows_per_sec=n/(endpoint-start),input_bytes=size,db_bytes=db.stat().st_size,
          output_bytes=len(encoded),peak_process_bytes=peak,output_sha256=hashlib.sha256(encoded).hexdigest())))

def native(folder):
    import media
    methods={"python":media.delta}
    ext={"win32":"dll","darwin":"dylib"}.get(sys.platform,"so")
    for tag in ("c","cpp","rust"):
        methods[tag]=media.load_native(folder/f"delta_{tag}.{ext}")
    # The primitive accepts byte buffers. It has no Unicode or language semantics.
    buffers = [t.encode() for t in ("","hello","تحليل الأداء","123 صباح الخير · post","عَرَبِيّ","A\0B")] + [b"\xff\x80"]
    checks={}
    for name, fn in methods.items():
        for b in buffers:
            assert fn(b,b[::-1]) == media.delta(b,b[::-1])
            try:
                fn(b,b+b"!")
            except ValueError:
                pass
            else:
                raise AssertionError("unequal lengths accepted")
        checks[name]=dict(byte_pairs=len(buffers),rejected_unequal_lengths=len(buffers))
    return checks

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scratch",type=Path,required=True)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--libs",type=Path)
    parser.add_argument("--sizes",type=int,nargs="+",default=[1000,10000,100000])
    parser.add_argument("--trials",type=int,default=5)
    parser.add_argument("--worker",type=float,help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.worker:
        return trial(args.scratch,args.worker,args.sizes[0])
    import psutil
    if not args.output or args.trials < 1 or any(n not in (1000,10000,100000,1000000) for n in args.sizes):
        parser.error("Specify --output, positive --trials and supported --sizes")
    args.scratch.mkdir(exist_ok=True,parents=True)
    args.output.parent.mkdir(exist_ok=True,parents=True)
    result = dict(platform=platform.platform(),python=sys.version,processor=platform.processor(),
        logical_cpus=os.cpu_count(),ram_bytes=psutil.virtual_memory().total,sqlite=sqlite3.sqlite_version,
        batch_size=BATCH,source_sha256=source_files(),sizes={},psutil=psutil.__version__)
    if args.libs:
        result["existing_native_byte_kernel"]=native(args.libs)
    limit_file=Path("/sys/fs/cgroup/memory.max")
    if limit_file.is_file():
        cap=limit_file.read_text().strip()
        result["cgroup_limit_bytes"]=int(cap) if cap.isdecimal() else None
    result["github_revision"]=os.getenv("GITHUB_SHA")
    for n in args.sizes:
        available=psutil.virtual_memory().available
        disk=shutil.disk_usage(args.scratch).free
        values=[]
        with tempfile.TemporaryDirectory(dir=args.scratch) as tmp:
            folder=Path(tmp)
            generate(folder,n)
            for iteration in range(args.trials):
                cmd=[sys.executable,"-X","utf8","-B",str(Path(__file__).resolve()),"--scratch",tmp,
                     "--sizes",str(n),"--worker",str(time.perf_counter())]
                value=json.loads(subprocess.check_output(cmd))
                values.append(value)
                (folder/"run.db").unlink()
                print(n,iteration+1,round(value["end_to_end_ms"]),"ms",flush=True)
        assert len({v["output_sha256"] for v in values})==1
        summary={}
        for k in values[0]:
            if k=="output_sha256":
                continue
            ordered=sorted(v[k] for v in values)
            summary[k]=dict(p50=statistics.median(ordered),p95=ordered[math.ceil(.95*len(ordered))-1])
        result["sizes"][n]=dict(trials=values,summary=summary,available_ram_start=available,free_disk_start=disk)
        result["ending_sha256"]=source_files()
        args.output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    if result["ending_sha256"] != result["source_sha256"]:
        print("Product sources changed during this profile. Repeat before release qualification.",file=sys.stderr)

if __name__=="__main__":
    main()
