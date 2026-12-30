"""Create and score a local six-second test clip. Never downloads models."""
import argparse,json,re,subprocess,sys,time,platform,hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from importlib.metadata import version
from PIL import Image,ImageDraw,ImageFont
import arabic_reshaper
from bidi.algorithm import get_display
from bench import peak_rss,media

LABELS=["Start with a clean cup","أضف الماء","Check the lid"]
SPOKEN="Start with a clean cup. Add water. Check the lid."

def distance(a,b):
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        old,row=row,[i]
        for j,y in enumerate(b,1):
            row.append(min(old[j]+1,row[j-1]+1,old[j-1]+(x!=y)))
    return row[-1]

def score(ref,text,words=False):
    def tokens(line):
        units=re.findall(r"\w+",line.casefold())
        return units if words else "".join(units)
    actual,expected=tokens(text),tokens(ref)
    edits=distance(expected,actual)
    return dict(reference_units=len(expected),edit_distance=edits,error_rate=edits/len(expected))

def make(w,font,voice):
    cmd=["ffmpeg","-loglevel","error","-nostdin","-n"]
    face=ImageFont.truetype(str(font),70)
    for i,line in enumerate(LABELS):
        image=Image.new("RGB",(960,540),"black" if i==1 else "white")
        ImageDraw.Draw(image).text((480,270),get_display(arabic_reshaper.reshape(line)),
            font=face,fill="white" if i==1 else "black",anchor="mm")
        path=w/f"test-{i}.png"
        image.save(path)
        if i==0: image.crop((120,218,840,320)).save(w/"patch.png")
        cmd+=["-loop","1","-t","2","-framerate","20","-i",str(path)]
    if voice: cmd+=["-i",str(voice)]
    cmd+=["-filter_complex","[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]","-map","[v]"]
    if voice: cmd+=["-map","3:a","-c:a","aac"]
    clip=w/"cuts.mp4"
    subprocess.run(cmd+["-pix_fmt","yuv420p","-c:v","libx264",str(clip)],check=True)
    return clip

def measure(fn):
    start=time.perf_counter()
    cpu=time.process_time()
    data=fn()
    elapsed=time.perf_counter()-start
    return data,dict(seconds=elapsed,videos_per_second=1/elapsed,
        parent_cpu_pct=100*(time.process_time()-cpu)/elapsed,
        process_lifetime_peak_rss_bytes=peak_rss())

def digest(path):
    with open(path,"rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dir",type=Path,help="new directory for generated images, video and test outputs")
    parser.add_argument("report",type=Path)
    parser.add_argument("--font",type=Path,default="C:/Windows/Fonts/arial.ttf")
    parser.add_argument("--voice",type=Path,help="WAV recording of the SPOKEN sentence")
    parser.add_argument("--model",type=Path,help="local converted faster-whisper tiny model")
    parser.add_argument("--ocr",default="tesseract")
    parser.add_argument("--tessdata",type=Path,required=True)
    args=parser.parse_args()
    if args.model and not args.voice: parser.error("supply --voice with --model")
    w=args.dir.resolve()
    w.mkdir(parents=True,exist_ok=False)
    clip=make(w,args.font,args.voice)
    settings=dict(ocr=args.ocr,lang="ara+eng",tessdata=args.tessdata,
        product="cup",asr=args.model,marker=(w/"patch.png",120,218))
    def execute(i):
        return media.analyze(clip,opening=w/f"opening-{i}.mp4",storyboard=w/f"board-{i}",**settings)
    res,first=measure(lambda:execute(1))
    again,second=measure(lambda:execute(2))
    stable=again==res
    starts=[s["start"] for s in res["shots"]]
    clip_info=json.loads(media.run("ffprobe","-v","error","-show_entries",
        "format=duration:stream=codec_type","-of","json",str(w/"opening-1.mp4")))
    exact=[s["ocr"]==l for s,l in zip(res["shots"],LABELS)]
    crossing=media.analyze(clip,transcript=[
        dict(start=1.98,end=2.04,text="عند"),dict(start=2.9,end=3.0,text="قبل"),
        dict(start=3.0,end=3.1,text="بعد")])
    marker_hits=[s["marker_match"] for s in res["shots"]]
    checks=dict(exact_shots=starts==[0.,2.,4.],sample_count=res["frames"]==24,
        opening_length=float(clip_info["format"]["duration"])==3,
        opening_silent=[s["codec_type"] for s in clip_info["streams"]]==["video"],
        opening_interval=[x["text"] for x in crossing["opening"]]==["عند","قبل"],
        boundary_assignment=[x["spoken"] for x in crossing["shots"]]==[[],["عند","قبل","بعد"],[]],
        thumbnails=len(list((w/"board-1").glob("*.png")))==3,
        patch=marker_hits==[True,False,False],stable_result=stable,
        mention=[s["product_mention"] for s in res["shots"]]==[True,False,False])
    res.update(truth=LABELS,ocr_exact=exact,checks=checks,timings=[first,second],
        gpu_acceleration_requested=False,platform=platform.platform(),python=sys.version,
        versions={pkg:version(pkg) for pkg in ["pillow","arabic-reshaper","python-bidi"]+
                  (["faster-whisper","ctranslate2","numpy"] if args.model else [])},
        hashes={p.name:digest(p) for p in [args.font,args.tessdata/"eng.traineddata",
            args.tessdata/"ara.traineddata",clip]+([args.voice] if args.voice else [])+
            ([args.model/"model.bin"] if args.model else [])},
        ffmpeg=media.run("ffmpeg","-version").decode().splitlines()[0],
        tesseract=media.run(args.ocr,"--version").decode().splitlines()[0])
    if checks["exact_shots"]:
        shots=res["shots"]
        res["arabic_cer"]=score(LABELS[1],shots[1]["ocr"])
        res["similarities"]={"first_last":media.similarity(shots[0],shots[2]),
            "first_middle":media.similarity(shots[0],shots[1])}
    if args.model:
        res["speech_truth"]=SPOKEN
        res["english_wer"]=score(SPOKEN," ".join(s["text"] for s in res["transcript"]),True)
    args.report.write_text(json.dumps(res,indent=2,ensure_ascii=False),encoding="utf8")
    print(checks,exact,first,second)
    if not all(checks.values()): raise SystemExit("Review failed structural checks")

if __name__=="__main__": main()
