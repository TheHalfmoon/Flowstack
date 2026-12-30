"""Offline revisions and shot citations for a single observed clip.

Each SQLite sidecar is immutable except for appending corrections. Export JSON
is portable and contains the original analysis and all subsequent word arrays.
"""
import argparse
import copy
import json
from pathlib import Path
import re
import sqlite3
import sys
from contextlib import closing
import media

SCHEMA="flowstack/media/2"
LIMIT=32*1024*1024

def _encode(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(",",":"))

def _check(ok,message):
    if not ok:
        raise ValueError(message)

def _load(path):
    with Path(path).open("rb") as stream:
        data=stream.read(LIMIT+1)
    _check(len(data)<=LIMIT,"media document exceeds 32 MiB")
    def unique(pairs):
        result=dict(pairs)
        _check(len(pairs)==len(result),"duplicate JSON key")
        return result
    def invalid(value):
        raise ValueError("non-finite JSON number")
    return json.loads(data.decode("utf-8-sig"),object_pairs_hook=unique,parse_constant=invalid)

def _parse(bundle):
    """Only accept media produced with one stable clip and observation identity."""
    _check(isinstance(bundle,dict),"expected media object")
    _check(len(_encode(bundle).encode())<=LIMIT,"media document exceeds 32 MiB")
    if "schema" in bundle:
        _check(set(bundle)=={"schema","analysis","edits"} and bundle["schema"]==SCHEMA,"unknown media schema")
        original,edits=bundle["analysis"],bundle["edits"]
    else:
        original,edits=bundle,[]
    _check(isinstance(original,dict) and isinstance(edits,list),"invalid media backup")
    observation=original.get("observation")
    _check(isinstance(observation,str) and 0<len(observation)<=512 and observation.strip()
           and not any(ord(c)<32 for c in observation),"missing observation")
    clip=original.get("clip_sha256")
    _check(isinstance(clip,str) and re.fullmatch("[0-9a-f]{64}",clip),"invalid clip SHA-256")
    duration=original.get("duration")
    _check(type(duration) in (int,float) and 0<duration<=600,"invalid duration")
    _check(isinstance(original.get("product",""),str),"invalid product")
    shots=original.get("shots")
    _check(isinstance(shots,list) and 0<len(shots)<=2400,"invalid shot count")
    for s in shots:
        _check(isinstance(s,dict) and all(type(s.get(k)) in (int,float) for k in ("start","end"))
               and (s.get("ocr") is None or isinstance(s.get("ocr"),str)),"invalid shot")
    media.validate_words(original.get("transcript"),duration)
    for words in edits:
        media.validate_words(words,duration)
    return original,edits

def resolve(bundle,revision=None,shot=None):
    """Resolve a saved citation without opening the source video or loading any models."""
    original,edits=_parse(bundle)
    if revision is None:revision=len(edits)+1
    _check(type(revision) is int and 1<=revision<=len(edits)+1,"unknown transcript revision")
    analysis=copy.deepcopy(original)
    words=analysis["transcript"] if revision==1 else copy.deepcopy(edits[revision-2])
    projection=media.assign_speech(words,analysis["shots"],analysis["duration"],analysis.get("product",""))
    analysis.update(projection)
    analysis.update(revision=revision,shot=shot,corrected=revision>1)
    if shot is None:
        return analysis
    _check(type(shot) is int and 1<=shot<=len(analysis["shots"]),"unknown shot number")
    s=analysis["shots"][shot-1]
    return dict(observation=analysis["observation"],clip_sha256=analysis["clip_sha256"],
        revision=revision,shot=shot,start=s["start"],end=s["end"],ocr=s.get("ocr"),spoken=s["spoken"],
        words=[words[i] for i in s["word_indices"]])

def _connect(path):
    return sqlite3.connect(Path(path).resolve().as_uri()+"?mode=rw",uri=True,timeout=5)

def _snapshot(conn):
    original=conn.execute("SELECT analysis FROM clip WHERE id=1").fetchone()
    _check(original,"missing analysis")
    changes=[json.loads(record[0]) for record in conn.execute("SELECT words FROM corrections ORDER BY revision")]
    return dict(schema=SCHEMA,analysis=json.loads(original[0]),edits=changes)

def restore(path,bundle):
    """Initialize a fresh file only. A failed validation must leave no destination."""
    resolve(bundle)
    original,changes=_parse(bundle)
    path=Path(path)
    with path.open("xb"):
        pass
    try:
        with closing(_connect(path)) as conn,conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("CREATE TABLE clip(id INTEGER PRIMARY KEY CHECK(id=1),analysis TEXT NOT NULL)")
            conn.execute("CREATE TABLE corrections(revision INTEGER PRIMARY KEY CHECK(revision>1),words TEXT NOT NULL)")
            conn.execute("INSERT INTO clip VALUES(1,?)",(_encode(original),))
            conn.executemany("INSERT INTO corrections VALUES(?,?)",
                             ((index,_encode(words)) for index,words in enumerate(changes,2)))
            _check(_snapshot(conn)==dict(schema=SCHEMA,analysis=original,edits=changes),"restore mismatch")
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return len(changes)+1

def create(path,analysis):
    return restore(path,dict(schema=SCHEMA,analysis=analysis,edits=[]))

def backup(path):
    with closing(_connect(path)) as conn,conn:
        conn.execute("BEGIN")
        return _snapshot(conn)

def read(path,revision=None):
    return resolve(backup(path),revision)

def citation(path,revision,shot):
    return resolve(backup(path),revision,shot)

def edit(path,expected_revision,words):
    """Replace the timed text in a new revision, keeping the clip and OCR unchanged."""
    with closing(_connect(path)) as conn,conn:
        conn.execute("BEGIN IMMEDIATE")
        data=_snapshot(conn)
        current=1+len(data["edits"])
        _check(type(expected_revision) is int and expected_revision==current,"stale transcript revision")
        data["edits"].append(words)
        resolve(data)
        conn.execute("INSERT INTO corrections VALUES(?,?)",(current+1,_encode(words)))
        return current+1

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("db",type=Path)
    commands=p.add_subparsers(dest="command",required=True)
    show=commands.add_parser("show")
    show.add_argument("--revision",type=int)
    show.add_argument("--shot",type=int)
    change=commands.add_parser("edit")
    change.add_argument("revision",type=int)
    change.add_argument("words",type=Path)
    for command in ("create","export","restore"):
        commands.add_parser(command).add_argument("file",type=Path)
    args=p.parse_args(argv)
    try:
        if args.command=="create":
            out={"revision":create(args.db,_load(args.file))}
        elif args.command=="edit":
            out={"revision":edit(args.db,args.revision,_load(args.words))}
        elif args.command=="restore":
            out={"revision":restore(args.db,_load(args.file))}
        elif args.command=="show":
            out=resolve(backup(args.db),args.revision,args.shot)
        else:
            data=backup(args.db)
            resolve(data)
            with args.file.open("x",encoding="utf8") as stream:
                stream.write(_encode(data))
            out={"revisions":1+len(data["edits"])}
        print(json.dumps(out,ensure_ascii=True))
    except (ValueError,OSError,sqlite3.Error) as error:
        print(json.dumps({"error":str(error)}),file=sys.stderr)
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
