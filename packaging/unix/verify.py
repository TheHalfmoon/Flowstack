"""Offline integration checks of extracted Linux packages. Requires unshare and ip."""
import argparse,hashlib,json,os,platform,re,selectors,shutil,socket,subprocess,sys,tarfile,tempfile,time
from pathlib import Path
from contextlib import contextmanager
from urllib.request import urlopen,Request
from urllib.error import HTTPError
import package
from installer import fingerprint,verify

def ensure(ok,description):
    if not ok:raise AssertionError(description)

def invoke(args,body=b"",code=0):
    proc=subprocess.run(args,input=body,capture_output=True,timeout=40)
    ensure(proc.returncode==code,(args[0],proc.returncode,proc.stderr.decode(errors="replace")[:280]))
    return proc.stdout

def extract(archive,folder):
    with tarfile.open(archive,"r:gz") as stream:
        stream.extractall(folder,filter="data")
    return folder/"Flowstack-Linux"/"installer.py"

@contextmanager
def server(cmd,owned=False):
    child=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(child.stdout,selectors.EVENT_READ)
            ensure(selector.select(15),"no service greeting")
        greeting=child.stdout.readline().decode("utf8")
        match=re.search(r"http://127\.0\.0\.1:\d+/",greeting)
        if not match:
            raise RuntimeError("service did not start: "+child.stderr.read(200).decode())
        yield match[0].rstrip("/")
    finally:
        child.stdin.close()
        if not owned:child.terminate()
        try:child.wait(timeout=6)
        except subprocess.TimeoutExpired:
            child.kill();child.wait()
            raise
        child.stdout.close();child.stderr.close()
        if owned:ensure(child.returncode==0,"owned service did not stop on EOF")

def request(base,path,body=None,status=200,raw=False):
    req=Request(base+path,data=None if body is None else json.dumps(body).encode(),
                headers={"Content-Type":"application/json"})
    try:
        with urlopen(req,timeout=10) as stream:
            ensure(stream.status==status,path)
            blob=stream.read()
            return blob if raw else json.loads(blob)
    except HTTPError as e:
        with e:
            message=e.read()
            ensure(e.code==status,(path,e.code,message[:180]))
            return json.loads(message)

def run(args,temp):
    home=temp/"private-home"
    home.mkdir(mode=0o700)
    os.environ["HOME"]=str(home)
    for name in list(os.environ):
        if name.upper().endswith("_PROXY") or name=="LOCALAPPDATA" or name.startswith("FLOWSTACK_"):
            os.environ.pop(name,None)
    args.out.mkdir(parents=True,exist_ok=True)
    legacy=args.v1.resolve()
    expected=(package.SOURCE/"docs/flowstack/v2/BASELINE.sha256").read_text("utf8")
    for line in expected.splitlines():
        digest,relative=line.split("  ",1)
        ensure(fingerprint(legacy/relative)==digest,"unexpected V1 input "+relative)
    upgrade_base=package.build(temp/"base",legacy,version="1.0-baseline")
    candidate=package.build(args.out)
    repeat=package.build(temp/"repeat")
    ensure(fingerprint(candidate)==fingerprint(repeat),"non-reproducible package")
    v1=extract(upgrade_base,temp/"baseline")
    v2=extract(candidate,temp/"candidate")
    bin_dir=temp/"offline application"
    exe=bin_dir/"flowstack"
    def install(script,verb,status=0):
        invoke([sys.executable,"-B",script,verb,"--prefix",bin_dir],code=status)
    db=home/".local/share/Flowstack/workspace.sqlite3"
    def cli(*words,path=db):
        return json.loads(invoke([exe,"cli","--db",path,*words]))
    evidence={"system":platform.platform(),"python":platform.python_version(),
              "network":socket.if_nameindex(),"sha256":fingerprint(candidate),
              "bytes":candidate.stat().st_size,"checks":[]}
    passed=evidence["checks"].append
    passed("identical independent package hashes")
    install(v2,"install")
    install(v2,"verify")
    files=verify(bin_dir)["files"]
    evidence["runtime_files"]=files
    with server([exe,"serve"]) as base:
        initial=request(base,"/state")
        ensure(initial["rows"]==[] and not initial["demo"],"expected empty workspace")
        for asset in ["/","/ui.js","/studio.js","/desk.js","/style.css","/studio.css","/desk.css"]:
            data=request(base,asset,raw=True)
            name="index.html" if asset=="/" else asset[1:]
            ensure(hashlib.sha256(data).hexdigest()==files["runtime/"+name],"packaged asset differs")
        ensure(db.is_file() and db.stat().st_mode & 0o077==0,"workspace permissions")
        passed("new offline empty profile, private file and seven HTTP assets")
        token={k:initial[k] for k in ("revision","collection")}
        request(base,"/demo",token,status=400)
        ensure(request(base,"/state")["rows"]==[],"unapproved change")
        request(base,"/demo",dict(**token,confirm=True))
        loaded=request(base,"/state")
        ensure(len(loaded["rows"])==66 and loaded["demo"],"demo import")
        payload=dict(name="leaders",arguments={},revision=loaded["revision"],collection=loaded["collection"])
        http=request(base,"/call",payload)
        ensure(http["items"][0]["id"]=="P1-10","demo ranking")
        request(base,"/backup?rev=1&collection="+initial["collection"],status=409)
        passed("approval, known ranking and stale backup")
    ensure(cli("call","leaders")==http,"CLI output")
    passed("restart and HTTP to CLI equality")
    msgs=[
        dict(id=1,method="initialize",params=dict(protocolVersion="2025-06-18")),
        dict(method="notifications/initialized"),
        dict(id=2,method="tools/list"),
        dict(id=3,method="tools/call",params=dict(name="leaders",arguments={})),
        dict(id=4,method="tools/call",params=dict(name="watch",arguments=dict(action="add",brand="Sample")))]
    messages=b"".join(json.dumps(dict(r,jsonrpc="2.0")).encode()+b"\n" for r in msgs)
    answers=[json.loads(row)["result"] for row in invoke([exe,"stdio"],messages).splitlines()]
    ensure(len(answers)==4 and answers[2]["structuredContent"]==http and answers[3]["isError"],"MCP results")
    evidence["tools"]=len(answers[1]["tools"])
    passed("stdio MCP ranking agreement and default read-only permissions")
    backup=temp/"sample.json"
    restored=temp/"recovered.sqlite"
    cli("backup",backup)
    cli("ingest",backup,"--approve",path=restored)
    ensure(cli("call","leaders",path=restored)==http,"restored evidence mismatch")
    ensure(cli("state",path=restored)["collection"]!=loaded["collection"],"restore identity reused")
    passed("CLI export and fresh-store restore")
    with server([sys.executable,"-B","-E","-s",bin_dir/"runtime/mac_host.py"],owned=True) as base:
        ensure(len(request(base,"/state")["rows"])==66,"child state mismatch")
    passed("Python host parent pipe lifecycle on Linux")
    keep=bin_dir/"local-untracked.txt"
    keep.write_text("preserve")
    install(v2,"remove",1)
    ensure(keep.exists(),"foreign file removed")
    keep.unlink()
    lock=bin_dir.parent/("."+bin_dir.name+".installing")
    lock.write_text("test")
    install(v2,"upgrade",1)
    ensure(lock.exists() and verify(bin_dir)["version"]=="2.0.0-local","installer lock ignored")
    lock.unlink()
    install(v2,"upgrade")
    ensure(cli("call","leaders")==http,"reinstall lost state")
    before=fingerprint(db)
    install(v2,"remove")
    ensure(not bin_dir.exists() and db.exists() and fingerprint(db)==before,"profile lost during removal")
    passed("unknown file refusal, lock, reinstall and profile-preserving removal")
    db1=temp/"v1.db"
    install(v1,"install")
    with server([exe,"serve","--db",db1]) as base:
        old=request(base,"/state")
        ensure(len(old["rows"])==66,"V1 baseline failed")
    install(v2,"upgrade")
    new=cli("state",path=db1)
    ensure(new["collection"]==old["collection"] and len(new["rows"])==66,"upgrade lost legacy collection")
    ensure(cli("call","leaders",path=db1)==http,"V1 to V2 upgrade changed leaders")
    install(v2,"remove")
    passed("V1 runtime to V2 upgrade preserving legacy collection and leaders")
    evidence["result"]="PASS for isolated Linux server workflows only"
    (args.out/"linux-check.json").write_text(json.dumps(evidence,indent=2)+"\n",encoding="utf8")
    print(evidence["result"],len(evidence["checks"]),evidence["sha256"])

def main():
    if sys.platform!="linux":raise SystemExit("Use Linux for this check")
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--v1",type=Path,default=package.SOURCE.parent/"Flowstack")
    args=p.parse_args()
    # Create a child-only namespace. No host routes or interfaces are reconfigured.
    if not os.getenv("FLOWSTACK_ISOLATED_CHILD"):
        env=dict(os.environ,FLOWSTACK_ISOLATED_CHILD=os.readlink("/proc/self/ns/net"))
        os.execvpe("unshare",["unshare","--user","--map-root-user","--net","--",sys.executable,
                              "-B",str(Path(__file__).resolve()),*sys.argv[1:]],env)
    ensure(os.environ["FLOWSTACK_ISOLATED_CHILD"]!=os.readlink("/proc/self/ns/net"),"same network namespace")
    ensure(socket.if_nameindex()==[(1,"lo")],"expected loopback-only network")
    invoke(["ip","link","set","lo","up"])
    with tempfile.TemporaryDirectory() as work:
        run(args,Path(work))

if __name__=="__main__":
    main()
