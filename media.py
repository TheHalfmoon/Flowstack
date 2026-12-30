"""Local video tools. Requires ffprobe and ffmpeg on PATH. All times in seconds."""
import argparse,ctypes,json,subprocess,math,hashlib
from decimal import Decimal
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

def validate_words(words, duration):
    """Manual intervals must survive verbatim and have an unambiguous shot."""
    if not isinstance(words, list) or len(words)>50000:
        raise ValueError("expected a timed text array of at most 50000 entries")
    previous=0
    for i,w in enumerate(words,1):
        if (not isinstance(w,dict) or set(w)!={"start","end","text"}
                or any(type(w[k]) not in (int,float) for k in ("start","end"))
                or not previous<=w["start"]<w["end"]<=duration
                or not isinstance(w["text"],str) or not w["text"].strip()
                or len(w["text"])>2000 or "\x00" in w["text"]):
            raise ValueError(f"invalid or out-of-range transcript entry {i}, clip ends at {duration}s")
        w["text"].encode("utf8")
        previous=w["start"]
    return words

def assign_speech(words, shots, duration, product=""):
    """Half-open shot intervals. A midpoint on a cut belongs to the next shot."""
    from bisect import bisect_right
    validate_words(words,duration)
    if (not shots or shots[0]["start"]!=0 or shots[-1]["end"]!=duration
            or any(not 0<=s["start"]<s["end"]<=duration for s in shots)
            or any(x["end"]!=y["start"] for x,y in zip(shots,shots[1:]))):
        raise ValueError("non-contiguous shots")
    starts=[Decimal(str(s["start"])) for s in shots]
    for s in shots:
        s["spoken"]=[];s["word_indices"]=[]
    for i,w in enumerate(words):
        mid=(Decimal(str(w["start"]))+Decimal(str(w["end"])))/2
        s=shots[bisect_right(starts,mid)-1]
        s["spoken"].append(w["text"]);s["word_indices"].append(i)
    for s in shots:
        text=s.get("ocr")
        s["product_mention"]=(product.casefold() in (" ".join(s["spoken"])+" "+(text or "")).casefold()
                              if product and (text is not None or words) else None)
    return dict(transcript=words,shots=shots,opening=[w for w in words if w["start"]<3],
                summary=" · ".join((s.get("ocr") or " ".join(s["spoken"]))[:90]
                                   for s in shots[:5] if s.get("ocr") or s["spoken"]))

def analyze(file,kernel=delta,transcript=None,ocr=None,lang="eng",tessdata=None,product="",asr=None,opening=None,storyboard=None,marker=None,observation=None,speech_language=None,player=None,player_language="en"):
    if asr and transcript is not None: raise ValueError("supply ASR or a transcript")
    if observation is not None and (not isinstance(observation,str) or not observation.strip() or len(observation)>512):
        raise ValueError("invalid observation reference")
    if player is not None:
        player=Path(player)
        if player.suffix.lower() not in (".html",".htm") or player_language not in ("en","ar"):
            raise ValueError("choose a new HTML path and en or ar")
        if player.exists():raise FileExistsError(player)
        if opening and player.resolve()==Path(opening).resolve():
            raise ValueError("choose separate destinations for MP4 and HTML")
    file=str(Path(file).resolve(strict=True))
    stat=Path(file).stat()
    with open(file,"rb") as stream: clip=hashlib.file_digest(stream,"sha256").hexdigest()
    info=json.loads(run("ffprobe","-v","error","-select_streams","v:0","-show_entries",
            "stream=codec_name,width,height,r_frame_rate:format=duration","-of","json",file))
    duration=float(info["format"]["duration"])
    if not info["streams"] or not 0<duration<=600:raise ValueError("expected video up to 600 seconds")
    speech=validate_words([] if transcript is None else transcript,duration)
    rejected=[]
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
    if asr:
        import numpy as np
        from faster_whisper import WhisperModel
        audio=run("ffmpeg","-v","error","-nostdin","-i",file,"-map","0:a:0",
                  "-t","600","-ac","1","-ar","16000","-f","f32le","-")
        samples=np.frombuffer(audio,dtype="<f4").astype(np.float32,copy=True)
        if not samples.size: raise ValueError("ASR requires a nonempty audio track")
        model=WhisperModel(str(Path(asr).resolve(strict=True)),device="cpu",compute_type="int8",cpu_threads=2,local_files_only=True)
        segments,_=model.transcribe(samples,language=speech_language,beam_size=2,word_timestamps=True,condition_on_previous_text=False)
        for segment in segments:
            for word in segment.words or []:
                item=dict(start=float(word.start),end=float(word.end),text=word.word.strip())
                if (0<=item["start"]<item["end"]<=duration and item["text"]
                        and (not speech or item["start"]>=speech[-1]["start"])):
                    speech.append(item)
                else:
                    rejected.append(item)
    if storyboard: Path(storyboard).mkdir(parents=True,exist_ok=False)
    shots=[]
    for i,(start,end) in enumerate(zip(cuts,cuts[1:]+[duration])):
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
        shots.append(dict(start=start,end=end,role="opening" if not i else "close" if end==duration else "body",
            frame_index=round(start*rate),motion=diffs[round(start*rate)],ocr=text,
            ocr_mode=method,thumbnail=thumbnail,sample_time=(start+end)/2,
            marker_mae=error,marker_match=error<=12 if error is not None else None,
            transition="hard-cut candidate" if i else "start",
            fingerprint=hashes[round(start*rate)]))
    result=dict(metadata=info,frames=len(diffs),sample_rate=rate,duration=duration,clip_sha256=clip,
        observation=observation,product=product,transcript_source="asr" if asr else "manual" if transcript is not None else "none",
        rejected_asr=rejected,structure="single take" if len(shots)==1 else "edited sequence",
        **assign_speech(speech,shots,duration,product),
        limits="Mean-luminance cuts and timed text only. Roles reflect position. Mentions do not establish visual presence.")
    if player is not None:
        from opening_player import build_player
        page=build_player(file,result,player_language)
    after=Path(file).stat()
    if (after.st_mtime_ns,after.st_size)!=(stat.st_mtime_ns,stat.st_size):
        raise ValueError("clip changed during analysis")
    if player is not None:
        with player.open("x",encoding="utf8") as stream:
            stream.write(page)
    return result

def similarity(x,y):
    return 1-sum(abs(a-b) for a,b in zip(x["fingerprint"],y["fingerprint"]))/2040
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file");p.add_argument("--transcript",help="JSON array with start,end,text")
    p.add_argument("--ocr",help="Tesseract executable");p.add_argument("--lang",default="eng")
    p.add_argument("--tessdata");p.add_argument("--asr",help="local faster-whisper model directory")
    p.add_argument("--speech-language",choices=["ar","en"],help="force recognition language, otherwise autodetect")
    p.add_argument("--observation",help="Flowstack observation reference")
    p.add_argument("--save",help="create a new transcript SQLite file linked to --observation")
    p.add_argument("--opening",help="new silent MP4 path");p.add_argument("--product",default="")
    p.add_argument("--player",help="new offline HTML with a silent opening loop and timed text")
    p.add_argument("--player-language",choices=["en","ar"],default="en")
    p.add_argument("--storyboard",help="new folder for one PNG per shot")
    p.add_argument("--marker",nargs=3,metavar=("PNG","X","Y"),help="fixed patch, left, top in pixels (requires Pillow)")
    p.add_argument("--kernel",help="trusted, locally built native delta library path")
    args=vars(p.parse_args())
    save=args.pop("save")
    if save and not args["observation"]:p.error("--save requires --observation")
    if args["marker"]:
        path,x,y=args["marker"]; args["marker"]=(path,int(x),int(y))
    args["kernel"]=load_native(args["kernel"]) if args["kernel"] else delta
    if args["transcript"]:args["transcript"]=json.loads(Path(args["transcript"]).read_text(encoding="utf8"))
    result=analyze(**args)
    if save:
        from transcript import create
        create(save,result)
    print(json.dumps(result,ensure_ascii=True,indent=2))
