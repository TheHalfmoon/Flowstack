"""Two local video jobs, rotating Python and native frame delta backends."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import media
from benchmark_v2 import native

def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--libs",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--scratch",type=Path,required=True)
    args=p.parse_args()
    ext={"win32":"dll","darwin":"dylib"}.get(sys.platform,"so")
    libraries={k:args.libs/f"delta_{k}.{ext}" for k in ("c","cpp","rust")}
    methods={"python":media.delta, **{tag:media.load_native(lib) for tag,lib in libraries.items()}}
    profile=dict(operating_system=platform.platform(),python=platform.python_version(),processor=platform.processor(),
                 multimedia=subprocess.check_output(["ffmpeg","-version"],encoding="utf8").splitlines()[0],
                 media_sha256=fingerprint(ROOT/"media.py"),library_sha256={k:fingerprint(v) for k,v in libraries.items()},
                 buffer_checks=native(args.libs),jobs={})
    args.scratch.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=args.scratch) as folder:
        for label,source in [("cuts", "color=c=white:s=960x540:r=20:d=6,negate=enable='between(t,2,3.99)'"),
                             ("motion","testsrc2=size=1280x720:rate=30:duration=8")]:
            clip=Path(folder)/f"{label}.mp4"
            subprocess.run(["ffmpeg","-v","error","-nostdin","-f","lavfi","-i",source,"-c:v","libx264","-threads","2",
                            "-preset","fast","-pix_fmt","yuv420p",str(clip)],check=True)
            words=[dict(start=0.2,end=1.1,text="مقارنة Product"),dict(start=1.8,end=2.2,text="frame 2")]
            reference=media.analyze(clip,transcript=words)
            timings={name:[] for name in methods}
            for trial in range(10):
                order=list(methods)
                shift=trial%len(order)
                for name in order[shift:]+order[:shift]:
                    start=time.perf_counter()
                    result=media.analyze(clip,methods[name],transcript=words)
                    timings[name].append(1000*(time.perf_counter()-start))
                    if result != reference:
                        raise AssertionError(f"Native mismatch at {label}/{name}/{trial}")
            summaries={}
            for name,times in timings.items():
                summaries[name]=dict(p50_ms=statistics.median(times),p95_ms=sorted(times)[math.ceil(.95*len(times))-1],
                                     wall_ms=times,exact=True)
                summaries[name]["p95_gain"]=1-summaries[name]["p95_ms"]/summaries["python"]["p95_ms"]
            profile["jobs"][label]=dict(clip_sha256=fingerprint(clip),metadata=reference["metadata"],frames=reference["frames"],
                                        shots=[x["start"] for x in reference["shots"]],methods=summaries)
            print(label,{k:round(v["p95_ms"],2) for k,v in summaries.items()},flush=True)
    profile["source_unchanged"]=profile["media_sha256"]==fingerprint(ROOT/"media.py")
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(profile,indent=2)+"\n",encoding="utf8")

if __name__=="__main__":
    main()
