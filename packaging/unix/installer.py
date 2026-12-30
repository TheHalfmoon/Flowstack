"""Install, upgrade, verify or remove a single-user Flowstack directory."""
import argparse,hashlib,json,os,shutil,sys,tempfile
from pathlib import Path

RECEIPT=".flowstack-install.json"
THIS=Path(__file__).resolve().parent

def fingerprint(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def inventory(folder):
    result={}
    for child in folder.rglob("*"):
        if child.is_symlink():
            raise ValueError("symlinks unsupported in application directory")
        if child.is_file():
            name=child.relative_to(folder).as_posix()
            if name!=RECEIPT:
                result[name]=fingerprint(child)
    return result

def verify(folder):
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("expected installed application directory")
    receipt=folder/RECEIPT
    if receipt.is_symlink() or not receipt.is_file():
        raise ValueError("missing Flowstack installation receipt")
    record=json.loads(receipt.read_text("utf8"))
    if record.get("product")!="Flowstack" or not record.get("files") or inventory(folder)!=record["files"]:
        raise ValueError("application files changed or unexpected files present. Preserve your work before upgrading")
    return record

def main():
    if sys.version_info<(3,11):
        raise SystemExit("Flowstack requires Python 3.11 or newer")
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation",choices=["install","upgrade","verify","remove"])
    p.add_argument("--prefix",type=Path,required=True,help="dedicated application directory")
    args=p.parse_args()
    raw=args.prefix.absolute()
    if raw.is_symlink() or raw.name in ("",".",".."):
        raise ValueError("expected dedicated application directory")
    target=raw.resolve()
    if target in {Path.home().resolve(),THIS} or target in THIS.parents or THIS in target.parents:
        raise ValueError("choose an independent application directory")
    os.umask(0o077)
    operation=args.operation
    if operation=="install":target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    lock=target.parent/("."+target.name+".installing")
    with lock.open("x",encoding="utf8") as stream:
        stream.write(str(os.getpid()))
    try:
        change(target,operation)
    finally:
        lock.unlink(missing_ok=True)

def change(target,operation):
    if operation!="install":
        before=verify(target)
    if operation=="verify":
        print(before["product"],before["version"],"verified")
        return
    if operation=="remove":
        shutil.rmtree(target)
        print("Removed the application. External profiles are preserved.")
        return
    if operation=="install" and target.exists():
        raise ValueError("application directory already exists")
    source=THIS/"payload"
    after=verify(source)
    if after["platform"]!=sys.platform:
        raise ValueError("package platform mismatch")
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".flowstack-") as scratch:
        stage=Path(scratch)/"new"
        shutil.copytree(source,stage)
        verify(stage)
        # A retained sibling can be restored manually even after interrupted upgrade.
        prior=target.parent/("."+target.name+".previous")
        if operation=="upgrade":
            if prior.exists() or prior.is_symlink():
                raise ValueError("prior upgrade incomplete. Inspect the retained application first")
            target.rename(prior)
        placed=False
        try:
            if target.exists() or target.is_symlink():
                raise ValueError("unexpected destination. Inspect the application folder before retrying")
            stage.rename(target)
            placed=True
            verify(target)
        except Exception:
            if placed:
                failed=target.parent/("."+target.name+".unverified-"+Path(scratch).name)
                target.rename(failed)
            if operation=="upgrade" and not target.exists() and not target.is_symlink():
                prior.rename(target)
            raise
        if operation=="upgrade":
            verify(prior)
            shutil.rmtree(prior)
    print("Installed",after["product"],after["version"],"at",target)

if __name__=="__main__":
    try:main()
    except (ValueError,OSError,KeyError) as exc:
        print(str(exc),file=sys.stderr)
        raise SystemExit(1)
