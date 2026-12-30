"""Optional FS04 speech evaluation. No network unless --fetch is present.

Read only the first 6 labeled test utterances per locale from Google FLEURS.
The paired-language splice is an ASR stress test, not natural code-switching.
"""
import argparse,hashlib,json,os,platform,re,statistics,subprocess,sys,tarfile,time,unicodedata
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import media
from native.bench import peak_rss

REV="70bb2e84b976b7e960aa89f1c648e09c59f894dd"
SOURCE="https://huggingface.co/datasets/google/fleurs/resolve/"+REV+"/data/"
N=6

def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()

def obtain(folder,locale):
    """Stream WAV members by basename, without extracting archive paths."""
    base=SOURCE+locale+"/"
    folder.mkdir(parents=True,exist_ok=False)
    with urlopen(base+"test.tsv",timeout=45) as f:
        tsv=f.read(4*1024*1024).decode("utf8")
    labels={row[1]:row[2] for row in (line.split("\t") for line in tsv.splitlines())}
    rows=[]
    with urlopen(base+"audio/test.tar.gz",timeout=60) as f,tarfile.open(fileobj=f,mode="r|gz") as archive:
        for entry in archive:
            name=Path(entry.name).name
            if not entry.isfile() or name not in labels or not re.fullmatch(r"\d+\.wav",name):
                continue
            if not 0<entry.size<=4*1024*1024:raise ValueError("unexpected audio length")
            path=folder/name
            with path.open("xb") as stream:
                stream.write(archive.extractfile(entry).read())
            rows.append(dict(audio=name,reference=labels[name],sha256=sha(path)))
            if len(rows)==N:break
    verify_sample(locale,rows)
    (folder/"labels.json").write_text(json.dumps(rows,ensure_ascii=False),encoding="utf8")

def units(text):
    words=re.findall(r"\w+",unicodedata.normalize("NFC",text.casefold()))
    return words,"".join(words)

def distance(a,b):
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        old,row=row,[i]
        for j,y in enumerate(b,1):
            row.append(min(old[j]+1,row[j-1]+1,old[j-1]+(x!=y)))
    return row[-1]

def errors(expected,actual):
    ref,output=units(expected),units(actual)
    result={}
    for i,name in enumerate(("word","character")):
        result[name+"_edits"]=distance(ref[i],output[i])
        result[name+"_reference"]=len(ref[i])
    return result


COHORTS=("english","arabic","saudi_dialect","mixed_natural")


def verify_sample(locale,rows):
    """Keep the original selection and waveform identities across hosted reruns."""
    evidence=json.loads((root/"docs/flowstack/v2/media/measurements.json").read_bytes())
    if evidence["revision"]!=REV or locale not in ("ar_eg","en_us"):
        raise ValueError("unexpected public speech source")
    frozen=evidence["cohorts"][locale]["rows"]
    if len(rows)!=N or len(frozen)!=N:
        raise ValueError("unexpected reference population")
    for row,expected in zip(rows,frozen):
        if ([row["audio"]]!=expected["utterances"] or [row["sha256"]]!=expected["input_sha256"]
                or tuple(map(len,units(row["reference"])))!=
                    (expected["word_reference"],expected["character_reference"])):
            raise ValueError("pinned FLEURS sample changed")


def timing(row, words, duration):
    """Measure exact token matches on one minimum-edit path. Never impute a missing time."""
    labels=row.get("timed_reference")
    if labels is None:
        return {}
    media.validate_words(labels,duration)
    ref=units(row["reference"])[0]
    if (not labels or len(ref)!=len(labels) or labels[0]["start"]!=row["start"]
            or max(w["end"] for w in labels)!=row["end"]
            or any(units(w["text"])[0]!=[token] for w,token in zip(labels,ref))):
        raise ValueError("word labels must reproduce reference tokens and speech boundaries")
    hyp=[(token,w) for w in words for token in units(w["text"])[0]]
    # Retain a byte per cell for deterministic backtracking, preferring diagonals on ties.
    if len(ref)*len(hyp)>4_000_000:
        raise ValueError("split long clips before scoring word times")
    directions=[]
    cost=list(range(len(hyp)+1))
    for i,token in enumerate(ref,1):
        prev,cost=cost,[i]
        choices=bytearray()
        for j,(value,_) in enumerate(hyp,1):
            alternatives=(prev[j-1]+(token!=value),prev[j]+1,cost[-1]+1)
            best=min(alternatives)
            cost.append(best)
            choices.append(alternatives.index(best))
        directions.append(choices)
    i,j=len(ref),len(hyp)
    start_error=end_error=0.0
    matched=0
    while i and j:
        step=directions[i-1][j-1]
        if step==0 and ref[i-1]==hyp[j-1][0]:
            expected,actual=labels[i-1],hyp[j-1][1]
            start_error+=abs(expected["start"]-actual["start"])
            end_error+=abs(expected["end"]-actual["end"])
            matched+=1
        if step!=2:i-=1
        if step!=1:j-=1
    return dict(timed_words=len(labels),matched_words=matched,
                start_abs_s=start_error,end_abs_s=end_error)


def validate_policy(policy,manifest_hash,model_hash):
    """Only apply predeclared thresholds to the corpus and model they identify."""
    if (not isinstance(policy,dict) or policy.get("manifest_sha256")!=manifest_hash
            or policy.get("model_sha256")!=model_hash
            or not isinstance(policy.get("thresholds"),dict)
            or set(policy["thresholds"])!=set(COHORTS)):
        raise ValueError("expected a matching manifest, model and four cohort policies")
    for rule in policy["thresholds"].values():
        keys={"min_clips","min_words","max_wer","max_cer","min_timing_coverage",
              "max_word_start_mae_s","max_word_end_mae_s"}
        if (not isinstance(rule,dict) or set(rule)!=keys
                or any(type(rule[k]) is not int or rule[k]<1 for k in ("min_clips","min_words"))
                or any(type(v) not in (float,int) or not 0<=v<float("inf") for v in rule.values())
                or not 0<rule["min_timing_coverage"]<=1):
            raise ValueError("invalid speech thresholds")
    return policy["thresholds"]


def qualify(summary,rule):
    if (summary["n"]<rule["min_clips"] or summary["reference_words"]<rule["min_words"]
            or summary["timed_words"]!=summary["reference_words"]):
        return "INCONCLUSIVE"
    if (summary["timing_coverage"]<rule["min_timing_coverage"] or summary["rejected_asr"]
            or any(summary[k]>rule["max_"+k] for k in ("wer","cer","word_start_mae_s","word_end_mae_s"))):
        return "FAIL"
    return "THRESHOLDS_MET_PENDING_LABEL_AUDIT"

def aggregate(rows):
    if not rows:return dict(n=0,wer=None,cer=None,decision="INCONCLUSIVE")
    words=sum(r["word_reference"] for r in rows)
    chars=sum(r["character_reference"] for r in rows)
    result=dict(n=len(rows),reference_words=words,reference_characters=chars,
                wer=sum(r["word_edits"] for r in rows)/words if words else None,
                cer=sum(r["character_edits"] for r in rows)/chars if chars else None,
                seconds=sum(r["seconds"] for r in rows),audio_seconds=sum(r["duration"] for r in rows),
                rejected_asr=sum(r["rejected_asr"] for r in rows),decision="DIAGNOSTIC")
    for field in ("start_gap_s","end_gap_s","splice_error_s"):
        values=[r[field] for r in rows if r.get(field) is not None]
        if values:
            result[field+"_n"]=len(values)
            result[field+"_mae"]=statistics.mean(abs(v) for v in values)
    timed=sum(r.get("timed_words",0) for r in rows)
    matched=sum(r.get("matched_words",0) for r in rows)
    result.update(timed_words=timed,matched_words=matched,
                  timing_coverage=matched/words if timed else None)
    for edge in ("start","end"):
        error=sum(r.get(edge+"_abs_s",0) for r in rows)
        result["word_"+edge+"_mae_s"]=error/matched if matched else None
    return result

def private_cases(path,model,thresholds=None):
    """Require independently labeled start/end of speech and a verified local clip."""
    import transcript
    items=transcript._load(path)
    groups={k:[] for k in COHORTS}
    seen=set()
    if not isinstance(items,list) or not items:raise ValueError("expected a nonempty list")
    for i,row in enumerate(items,1):
        if not isinstance(row,dict) or row.get("authorized") is not True or row.get("independent") is not True:
            raise ValueError(f"rights or independent annotation unconfirmed on row {i}")
        file=(path.parent/row["file"]).resolve(strict=True)
        if not file.is_relative_to(path.parent.resolve()) or not file.is_file():
            raise ValueError("clip outside manifest directory")
        group=row["cohort"]
        if group not in groups:raise ValueError("unknown speech cohort")
        ref=row["reference"]
        if not isinstance(ref,str) or not units(ref)[0]:raise ValueError("missing reference tokens")
        if thresholds and row.get("natural") is not True:
            raise ValueError("qualification requires independently attested natural speech")
        if group=="mixed_natural" and not (re.search(r"[A-Za-z]",ref) and re.search(r"[ء-ي]",ref)):
            raise ValueError("natural mixed evaluation requires both Arabic and Latin script")
        digest=sha(file)
        if row["sha256"]!=digest or digest in seen:raise ValueError("duplicate or changed clip")
        seen.add(digest)
        start=time.perf_counter()
        result=media.analyze(file,observation=f"evidence-{i}",asr=model,
            speech_language={"english":"en","arabic":"ar","saudi_dialect":"ar"}.get(group))
        elapsed=time.perf_counter()-start
        if result["clip_sha256"]!=digest:raise ValueError("clip changed during scoring")
        media.validate_words([{"start":row["start"],"end":row["end"],"text":ref}],result["duration"])
        words=result["transcript"]
        groups[group].append(dict(index=i,seconds=elapsed,duration=result["duration"],
            rejected_asr=len(result["rejected_asr"]),
            start_gap_s=words[0]["start"]-row["start"] if words else None,
            end_gap_s=row["end"]-max(w["end"] for w in words) if words else None,
            **timing(row,words,result["duration"]),
            **errors(ref," ".join(w["text"] for w in words))))
    scores={k:dict(summary=aggregate(v),rows=v) for k,v in groups.items()}
    if thresholds:
        for cohort,group in scores.items():
            group["summary"]["decision"]=qualify(group["summary"],thresholds[cohort])
    return scores

def run_case(folder,paths,labels,model,language):
    for source,meta in zip(paths,labels):
        if sha(source)!=meta["sha256"]:raise ValueError("input audio changed")
    pcm=[]
    for path in paths:
        pcm.append(media.run("ffmpeg","-nostdin","-v","error","-i",str(path),
                            "-ac","1","-ar","16000","-f","s16le","-"))
    splice=len(pcm[0])/32000 if len(paths)>1 else None
    raw=folder/"speech.pcm";raw.write_bytes(b"".join(pcm))
    file=folder/"test.mkv"
    media.run("ffmpeg","-nostdin","-v","error","-y","-f","lavfi","-i","color=black:s=160x90:r=20",
              "-f","s16le","-ar","16000","-ac","1","-i",str(raw),"-shortest","-c:v","libx264",
              "-c:a","pcm_s16le","-threads","2",str(file))
    start=time.perf_counter()
    record=media.analyze(file,observation="eval-"+paths[0].stem,asr=model,speech_language=language)
    elapsed=time.perf_counter()-start
    words=record["transcript"]
    actual=" ".join(w["text"] for w in words)
    expected=" ".join(r["reference"] for r in labels)
    duration=raw.stat().st_size/32000
    switch=None
    if splice:
        # First word visibly belonging to the second script, not an aligned human timestamp.
        pattern=r"[A-Za-z]" if paths[1].parent.name=="en_us" else r"[\u0621-\u064a]"
        switch=next((w["start"]-splice for w in words if re.search(pattern,w["text"])),None)
    return dict(utterances=[p.name for p in paths],input_sha256=[m["sha256"] for m in labels],
                seconds=elapsed,duration=duration,rejected_asr=len(record["rejected_asr"]),
                start_gap_s=words[0]["start"] if words else None,
                end_gap_s=duration-words[-1]["end"] if words else None,splice_error_s=switch,
                **errors(expected,actual))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("--fetch",action="store_true")
    p.add_argument("--model",type=Path)
    p.add_argument("--libs",type=Path)
    p.add_argument("--out",type=Path)
    p.add_argument("--manifest",type=Path,help="independently labeled local clip manifest")
    p.add_argument("--policy",type=Path,help="frozen private manifest, model and cohort thresholds")
    p.add_argument("--fixture",type=Path)
    p.add_argument("--ocr")
    p.add_argument("--tessdata",type=Path)
    args=p.parse_args()
    locales=("ar_eg","en_us")
    if args.policy and not args.manifest:p.error("--policy requires --manifest")
    if args.fetch and args.manifest:p.error("choose a private manifest or FLEURS")
    if args.fetch:
        for locale in locales:
            obtain(args.folder/locale,locale)
            print("cached",locale,flush=True)
    if not args.model or not args.out:
        if args.fetch:return
        p.error("specify both --model and --out")
    if args.libs:sys.path.insert(0,str(args.libs.resolve()))
    from importlib.metadata import version
    result=dict(dataset="Google FLEURS, test",revision=REV,license="CC BY 4.0",
                machine=platform.platform(),processor=platform.processor(),cpu_count=os.cpu_count(),
                python=platform.python_version(),model=args.model.name,model_sha256=sha(args.model/"model.bin"),
                runtime={name:version(name) for name in ("ctranslate2","faster-whisper","numpy")},
                ffmpeg=media.run("ffmpeg","-version").decode().splitlines()[0],
                compute="cpu int8, 2 threads, beam 2",cohorts={})
    if args.manifest:
        import transcript
        revision=sha(args.manifest)
        thresholds=None
        if args.policy:
            result["policy_sha256"]=sha(args.policy)
            thresholds=validate_policy(transcript._load(args.policy),revision,result["model_sha256"])
        result.update(dataset="local independent labels",revision=revision,license="operator-attested",
                      cohorts=private_cases(args.manifest,args.model,thresholds))
        if (sha(args.manifest)!=revision or sha(args.model/"model.bin")!=result["model_sha256"]
                or args.policy and sha(args.policy)!=result["policy_sha256"]):
            raise ValueError("speech inputs changed during evaluation")
        result["process_lifetime_peak_rss_bytes_excluding_children"]=peak_rss()
        with args.out.open("x",encoding="utf8") as out:
            out.write(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
        return
    examples={lang:json.loads((args.folder/lang/"labels.json").read_text("utf8")) for lang in locales}
    for locale in locales:verify_sample(locale,examples[locale])
    with TemporaryDirectory(dir=args.folder) as tmp:
        for cohort in ["ar_eg","en_us","mixed_splice","saudi_dialect","mixed_natural"]:
            rows=[]
            if cohort in locales or cohort=="mixed_splice":
                for i in range(N):
                    selection=[cohort] if cohort in locales else list(locales if i%2 else reversed(locales))
                    labels=[examples[lang][i] for lang in selection]
                    paths=[args.folder/lang/row["audio"] for lang,row in zip(selection,labels)]
                    rows.append(run_case(Path(tmp),paths,labels,args.model,cohort[:2] if cohort in locales else None))
            result["cohorts"][cohort]=dict(summary=aggregate(rows),rows=rows)
            print(cohort,aggregate(rows),flush=True)
        if args.fixture and args.ocr:
            start=time.perf_counter()
            value=media.analyze(args.fixture,ocr=args.ocr,lang="eng+ara",tessdata=args.tessdata,
                                observation="six-second-fixture",opening=Path(tmp)/"opening.mp4",
                                storyboard=Path(tmp)/"board")
            expected=["Start with a clean cup","أضف الماء","Check the lid"]
            shots=value["shots"]
            cut_errors=[abs(r["start"]-i*2) for i,r in enumerate(shots)]
            if len(shots)!=3 or not all((Path(tmp)/"board"/r["thumbnail"]).is_file() for r in shots):
                raise ValueError("unexpected storyboard")
            opening=float(media.run("ffprobe","-v","error","-show_entries","format=duration","-of",
                                    "csv=p=0",str(Path(tmp)/"opening.mp4")))
            result["synthetic_ocr"]=dict(seconds=time.perf_counter()-start,opening_s=opening,
                clip_sha256=value["clip_sha256"],cut_error_s=cut_errors,ocr=[r["ocr"] for r in shots],
                tesseract=media.run(args.ocr,"--version").decode().splitlines()[0],
                errors=[errors(ref,r["ocr"]) for ref,r in zip(expected,shots)])
    result["process_lifetime_peak_rss_bytes_excluding_children"]=peak_rss()
    args.out.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf8")

if __name__=="__main__":
    main()
