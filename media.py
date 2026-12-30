"""Local video tools. Requires ffprobe and ffmpeg on PATH. All times in seconds."""
import argparse,ctypes,json,subprocess,math
from pathlib import Path
from tempfile import TemporaryDirectory

def delta(a,b):
    if len(a)!=len(b):raise ValueError("length mismatch")
    return sum(abs(x-y) for x,y in zip(a,b))

def load_native(path):
    kernel=ctypes.CDLL(str(Path(path).resolve())).fs_delta
    kernel.argtypes=[ctypes.c_char_p,ctypes.c_char_p,ctypes.c_size_t]
    kernel.restype=ctypes.c_uint64
    def invoke(a,b):
        if len(a)!=len(b):raise ValueError("length mismatch")
        return kernel(a,b,len(a))
    return invoke

def run(*cmd):
    return subprocess.check_output(cmd,timeout=120)

def read_caption(png,ocr,lang,tessdata):
    args=["--tessdata-dir",str(tessdata)] if tessdata else []
    def scan(path,languages,psm):
        return run(ocr,str(path),"stdout","-l",languages,"--psm",psm,*args).decode("utf8").strip()
    text=scan(png,lang,"6") or scan(png,lang.split("+")[0],"7")
    if text: return text,"block-or-line"
    try:
        from PIL import Image,ImageOps
    except ImportError:
        return "","empty"
    # Only retry a light, sparse background. Keep uncorrected OCR for review.
    with Image.open(png) as image:
        box=image.convert("L").point(lambda p:255 if p<128 else 0).getbbox()
        if box and box[2]-box[0]<image.width*.90 and box[3]-box[1]<image.height*.45:
            path=Path(png).with_name("caption.png")
            ImageOps.expand(image.crop(box),border=20,fill="white").save(path)
            return scan(path,lang,"13"),"cropped-raw-line"
    return "","empty"

def marker_error(png,marker):
    """Compare a known, fixed-location patch in source pixels. No object inference."""
    from PIL import Image
    path,x,y=marker
    with Image.open(path) as template,Image.open(png) as image:
        w,h=template.size
        if x<0 or y<0 or x+w>image.width or y+h>image.height:
            raise ValueError("marker rectangle outside scene")
        patch=image.crop((x,y,x+w,y+h)).convert("RGB")
        return round(delta(template.convert("RGB").tobytes(),patch.tobytes())/(w*h*3),3)

def analyze(file,kernel=delta,transcript=None,ocr=None,lang="eng",tessdata=None,product="",asr=None,opening=None,storyboard=None,marker=None):
    if asr and transcript is not None: raise ValueError("supply ASR or a transcript")
    file=str(Path(file).resolve(strict=True))
    info=json.loads(run("ffprobe","-v","error","-select_streams","v:0","-show_entries",
            "stream=codec_name,width,height,r_frame_rate:format=duration","-of","json",file))
    duration=float(info["format"]["duration"])
    if not info["streams"] or not 0<duration<=600:raise ValueError("expected video up to 600 seconds")
    if opening:
        run("ffmpeg","-v","error","-nostdin","-n","-i",file,"-t","3","-an","-c:v","libx264",str(opening))
    rate=4
    cmd=["ffmpeg","-v","error","-nostdin","-i",file,"-map","0:v:0","-an","-vf",
         f"fps={rate}:round=up,scale=96:54,format=gray","-frames:v",str(600*rate),"-f","rawvideo","-"]
    size=96*54;previous=None;cuts=[];hashes=[];diffs=[]
    with subprocess.Popen(cmd,stdout=subprocess.PIPE) as proc:
        while frame:=proc.stdout.read(size):
            if len(frame)!=size:raise ValueError("truncated frame")
            stamp=len(diffs)/rate
            diff=kernel(previous,frame)/size if previous else 0.0
            if previous is None or (diff>=32 and stamp<duration):cuts.append(stamp)
            # A coarse brightness fingerprint for near-duplicate screening.
            hashes.append([sum(frame[i:i+size//8])//(size//8) for i in range(0,size,size//8)])
            diffs.append(round(diff,4)); previous=frame
        if proc.wait(): raise ValueError("decoder failed")
    if not diffs:raise ValueError("empty video")
    speech=transcript or []
    if asr:
        import numpy as np
        from faster_whisper import WhisperModel
        audio=run("ffmpeg","-v","error","-nostdin","-i",file,"-map","0:a:0",
                  "-t","600","-ac","1","-ar","16000","-f","f32le","-")
        samples=np.frombuffer(audio,dtype="<f4").astype(np.float32,copy=True)
        if not samples.size: raise ValueError("ASR requires a nonempty audio track")
        model=WhisperModel(str(Path(asr).resolve(strict=True)),device="cpu",compute_type="int8",cpu_threads=2,local_files_only=True)
        segments,_=model.transcribe(samples,beam_size=2,word_timestamps=True,condition_on_previous_text=False)
        speech=[dict(start=float(w.start),end=float(w.end),text=w.word.strip()) for s in segments for w in s.words or [] if w.end>w.start]
    if not all(0<=s['start']<s['end'] and math.isfinite(s['end']) and isinstance(s['text'],str) for s in speech):
        raise ValueError("invalid timed transcript")
    if storyboard: Path(storyboard).mkdir(parents=True,exist_ok=False)
    shots=[]
    for i,(start,end) in enumerate(zip(cuts,cuts[1:]+[duration])):
        words=[s["text"] for s in speech if start<=(s["start"]+s["end"])/2<end]
        text=method=error=thumbnail=None
        if ocr or storyboard or marker:
            with TemporaryDirectory() as folder:
                png=Path(folder)/"sample.png"
                run("ffmpeg","-v","error","-nostdin","-ss",str((start+end)/2),"-i",file,
                    "-map","0:v:0","-frames:v","1",str(png))
                if storyboard:
                    thumbnail=f"shot-{i+1:04d}.png"
                    (Path(storyboard)/thumbnail).write_bytes(png.read_bytes())
                if marker: error=marker_error(png,marker)
                if ocr:
                    filters="format=gray"+(",negate" if sum(hashes[round(start*rate)])/8<90 else "")
                    gray=Path(folder)/"gray.png"
                    run("ffmpeg","-v","error","-nostdin","-i",str(png),"-vf",filters,"-frames:v","1",str(gray))
                    text,method=read_caption(gray,ocr,lang,tessdata)
        hits=bool(product and product.casefold() in (" ".join(words)+" "+(text or "")).casefold())
        shots.append(dict(start=start,end=end,role="opening" if not i else "close" if end==duration else "body",
            frame_index=round(start*rate),motion=diffs[round(start*rate)],ocr=text,spoken=words,
            ocr_mode=method,thumbnail=thumbnail,sample_time=(start+end)/2,
            marker_mae=error,marker_match=error<=12 if error is not None else None,
            transition="hard-cut candidate" if i else "start",
            product_mention=hits if product and (text is not None or speech) else None,
            fingerprint=hashes[round(start*rate)]))
    return dict(metadata=info,frames=len(diffs),sample_rate=rate,opening=[x for x in speech if x['start']<3 and x['end']>0],
        shots=shots,transcript=speech,structure="single take" if len(shots)==1 else "edited sequence",
        summary=" · ".join((s["ocr"] or " ".join(s["spoken"]))[:90] for s in shots[:5] if s["ocr"] or s["spoken"]),
        limits="Mean-luminance cuts and timed text only. Roles reflect position. Mentions do not establish visual presence.")
def similarity(x,y):
    return 1-sum(abs(a-b) for a,b in zip(x["fingerprint"],y["fingerprint"]))/2040
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file");p.add_argument("--transcript",help="JSON array with start,end,text")
    p.add_argument("--ocr",help="Tesseract executable");p.add_argument("--lang",default="eng")
    p.add_argument("--tessdata");p.add_argument("--asr",help="local faster-whisper model directory")
    p.add_argument("--opening",help="new silent MP4 path");p.add_argument("--product",default="")
    p.add_argument("--storyboard",help="new folder for one PNG per shot")
    p.add_argument("--marker",nargs=3,metavar=("PNG","X","Y"),help="fixed patch, left, top in pixels (requires Pillow)")
    p.add_argument("--kernel",help="trusted, locally built native delta library path")
    args=vars(p.parse_args())
    if args["marker"]:
        path,x,y=args["marker"]; args["marker"]=(path,int(x),int(y))
    args["kernel"]=load_native(args["kernel"]) if args["kernel"] else delta
    if args["transcript"]:args["transcript"]=json.loads(Path(args["transcript"]).read_text(encoding="utf8"))
    print(json.dumps(analyze(**args),ensure_ascii=True,indent=2))
