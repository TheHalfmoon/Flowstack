"""Offline installer. Run from the extracted distribution, never an installed directory."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import uuid

MANIFEST="build.json"

def fingerprint(root):
    root=root.resolve(strict=True)
    recorded={}
    for file in sorted(root.rglob("*")):
        if file.is_symlink() or file.is_junction() or not file.resolve().is_relative_to(root):
            raise ValueError("Links are not supported in this installation.")
        if file.is_file() and file != root/MANIFEST:
            recorded[file.relative_to(root).as_posix()]=hashlib.sha256(file.read_bytes()).hexdigest()
    return recorded

def verify(root):
    doc=json.loads((root/MANIFEST).read_bytes())
    if doc.get("product")!="Flowstack-Windows-x64" or doc.get("files")!=fingerprint(root):
        raise ValueError("Unknown or modified files. Use a clean application folder and keep your data separately.")
    return doc

def retire(old, parent):
    if old.resolve().parent!=parent or old.is_symlink() or old.is_junction():
        raise ValueError("Unexpected backup path")
    verify(old)
    # Remove only files verified against the manifest. Keep all unrelated files.
    for path in sorted(old.rglob("*"),key=lambda p:-len(p.parts)):
        if not path.resolve().is_relative_to(old):
            raise ValueError("Unexpected installation path")
        if path.is_file():
            path.unlink()
        else:
            path.rmdir()
    old.rmdir()

def apply(source,destination,remove=False):
    source=source.resolve(strict=True)
    archive=verify(source)
    if destination.is_symlink() or destination.is_junction():
        raise ValueError("Select a plain installation directory.")
    target=destination.resolve()
    if target==target.parent or source.is_relative_to(target) or target.is_relative_to(source):
        raise ValueError("Choose a separate installation directory.")
    target.parent.mkdir(parents=True,exist_ok=True)
    existing=target.exists()
    if existing:
        verify(target)
    elif remove:
        raise ValueError("No installation was found.")
    old=target.with_name(".flowstack-old-"+uuid.uuid4().hex)
    new=target.with_name(".flowstack-new-"+uuid.uuid4().hex)
    if not remove:
        shutil.copytree(source,new)
        if verify(new)!=archive:
            raise ValueError("Staging failed. The original installation is intact.")
    if existing:
        target.rename(old)
    try:
        if not remove:
            new.rename(target)
    except OSError:
        if existing and not target.exists():
            old.rename(target)
        raise
    if existing:
        retire(old,target.parent)
    print(json.dumps(dict(action="removed" if remove else "upgraded" if existing else "installed",
                          path=str(target),revision=archive["revision"])))

if __name__=="__main__":
    arguments=argparse.ArgumentParser()
    arguments.add_argument("action",choices=("install","remove"))
    arguments.add_argument("directory",type=Path,nargs="?",default=Path(os.environ["LOCALAPPDATA"])/"Programs"/"Flowstack")
    args=arguments.parse_args()
    apply(Path(__file__).resolve().parent/"Flowstack",args.directory,args.action=="remove")
