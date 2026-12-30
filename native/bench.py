"""Reproducible CPU-only differential. Usage: python native/bench.py LIB_DIR OUT.json [VIDEO]"""
from pathlib import Path
import json,platform,random,statistics,sys,time,tracemalloc,os
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import media
def peak_rss():
    """Process lifetime high water mark. Excludes subprocesses."""
    if sys.platform=="win32":
        import ctypes as c
        class Counters(c.Structure):
            _fields_=[("size",c.c_uint32),("faults",c.c_uint32),("peak",c.c_size_t),
                      ("rest",c.c_size_t*7)]
        counters=Counters()
        counters.size=c.sizeof(counters)
        if not c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(-1),c.byref(counters),counters.size):
            raise c.WinError()
        return counters.peak
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=="darwin" else 1024)

def measure(fn,n):
    times=[]; cpu=[]
    for _ in range(n):
        t=time.perf_counter(); c=time.process_time(); result=fn()
        times.append(time.perf_counter()-t);cpu.append(time.process_time()-c)
    tracemalloc.start(); fn(); _,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
    # The Windows process clock can be coarser than an individual kernel.
    # Use a separate sustained sample when the timed loop was too short.
    elapsed=sum(times); proc=sum(cpu); count=n
    if elapsed<0.5:
        count=0; start=time.perf_counter(); c=time.process_time()
        while time.perf_counter()-start<0.65:
            fn(); count+=1
        elapsed=time.perf_counter()-start; proc=time.process_time()-c
    return dict(median_ms=1000*statistics.median(times),min_ms=1000*min(times),
                process_seconds=proc,process_cpu_pct=100*proc/elapsed,
                cpu_sample_seconds=elapsed,cpu_sample_iterations=count,
                peak_python_bytes=peak,iterations=n,throughput_per_sec=1/statistics.median(times),
                wall_ms=[round(1000*t,5) for t in times],process_lifetime_peak_rss_bytes=peak_rss())
def main(folder,out,clip=None):
    dll={'Windows':'dll','Darwin':'dylib'}.get(platform.system(),'so')
    methods={'python':media.delta}
    for tag in ('c','cpp','rust'):
        methods[tag]=media.load_native(Path(folder)/f'delta_{tag}.{dll}')
    rng=random.Random(131)
    cases=[(rng.randbytes(n),rng.randbytes(n)) for n in [0,1,2,3,7,16,31,96,255,1024,5184,65536]+[rng.randrange(1,10240) for _ in range(100)]]
    cases.extend([(b'\0'*5184,b'\xff'*5184),(b'abc',b'abc')])
    expected=[media.delta(*xy) for xy in cases]
    batch=[(rng.randbytes(5184),rng.randbytes(5184)) for _ in range(200)]
    report=dict(platform=platform.platform(),python=sys.version,processor=platform.processor(),
                logical_cpu_count=os.cpu_count(),gpu_used=False,seed=131,tests=len(cases),
                batch_pairs=len(batch),bytes_per_frame=5184,methods={})
    if clip: reference=media.analyze(clip)
    for name,fn in methods.items():
        if [fn(*xy) for xy in cases]!=expected: raise AssertionError(name)
        try: fn(b"a",b"")
        except ValueError: pass
        else: raise AssertionError("unequal lengths accepted")
        m=report['methods'][name]={'exact':True,'kernel':measure(lambda:sum(fn(*xy) for xy in batch),9)}
        m["kernel"]["pairs_per_second"]=len(batch)*m["kernel"]["throughput_per_sec"]
        if clip:
            result=media.analyze(clip,fn)
            if result!=reference: raise AssertionError("video differential mismatch "+name)
            m['whole_video']=measure(lambda:media.analyze(clip,fn),5)
            m['whole_video']['frames_per_second']=result['frames']*m['whole_video']['throughput_per_sec']
            m['whole_video']['exact']=True
            m['shots']=[s['start'] for s in result['shots']]
        Path(out).write_text(json.dumps(report,indent=2))
    Path(out).write_text(json.dumps(report,indent=2))
    print(report['platform'],[(k,round(v['kernel']['median_ms'],3),round(v.get('whole_video',{}).get('median_ms',0),2)) for k,v in report['methods'].items()])
if __name__=='__main__':main(*sys.argv[1:])
