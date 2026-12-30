"""Local Flowstack client. Use UTF-8 JSON on stdin or a single argument."""
import argparse,base64,sys,sqlite3,json
from pathlib import Path
from engine import Store,mutates,encode
from ledger import decode,MAX_UPLOAD

def packet(path):
    path=Path(path)
    if path.stat().st_size>MAX_UPLOAD:raise ValueError("Upload exceeds 32 MiB")
    return dict(format="csv" if path.suffix.lower()==".csv" else "json",bytes=base64.b64encode(path.read_bytes()).decode())

def execute(args):
    if args.action=="restore":
        if not args.approve or Path(args.db).exists():raise ValueError("Approve restoration to a new database path")
        doc=decode(Path(args.file).read_bytes())
        s=Store(args.db)
        return s.request("restore_file",dict(**s.request("token"),backup=doc,confirm=True))
    s=Store(args.db)
    token=s.request("token")
    if args.action=="removal":
        return s.request("removal",dict(**token,scope=args.scope,account=args.account,confirm=args.approve,receipt=args.receipt))
    if args.action=="call":
        a=decode(sys.stdin.buffer.read() if args.arguments=="-" else args.arguments.encode())
        return s.request("call",dict(**token,name=args.name,arguments=a,approve=args.approve,sequence=args.sequence))
    if args.action=="ingest":
        body=dict(**token,**packet(args.file),new_history=args.new_history)
        plan=s.request("preview",body)
        if not args.approve:return plan
        return s.request("ingest",dict(**body,confirm=True,receipt=args.receipt or plan["receipt"]))
    if args.action=="backup":
        original=s.request("backup",token)
        with Path(args.file).open("xb") as f:f.write(encode(original).encode())
        return dict(ok=True,**token)
    if args.action=="demo":return s.request("demo",dict(**token,confirm=args.approve))
    if args.action=="postral":
        from postral import transfer
        return transfer(decode(Path(args.file).read_bytes()),args.exe,args.profile,args.approve)
    return s.request(args.action)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db",required=True)
    sub=ap.add_subparsers(dest="action",required=True)
    tool=sub.add_parser("call")
    tool.add_argument("name");tool.add_argument("arguments",nargs="?",default="{}")
    tool.add_argument("--sequence",type=int)
    ing=sub.add_parser("ingest");ing.add_argument("file");ing.add_argument("--receipt")
    ing.add_argument("--new-history",action="store_true")
    restore=sub.add_parser("restore");restore.add_argument("file");restore.add_argument("--approve",action="store_true")
    remove=sub.add_parser("removal")
    remove.add_argument("scope",choices=["workspace","instagram"])
    remove.add_argument("--account")
    remove.add_argument("--approve",action="store_true")
    remove.add_argument("--receipt")
    sub.add_parser("backup").add_argument("file")
    sub.add_parser("state");sub.add_parser("token")
    send=sub.add_parser("postral");send.add_argument("file");send.add_argument("--exe",required=True);send.add_argument("--profile",required=True)
    for cmd in [tool,ing,sub.add_parser("demo"),send]:cmd.add_argument("--approve",action="store_true")
    try:
        result=execute(ap.parse_args())
        sys.stdout.buffer.write(encode(result).encode()+b"\n")
        return 0
    except (ValueError,TypeError,RecursionError,sqlite3.Error,OSError) as exc:
        sys.stderr.buffer.write(encode(dict(error=str(exc),code=type(exc).__name__)).encode()+b"\n")
        return 2
if __name__=="__main__":sys.exit(main())
