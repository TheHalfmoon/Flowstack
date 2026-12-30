"""Install and requalify an extracted build in a disposable Windows profile."""
from pathlib import Path
import hashlib,json,os,platform,subprocess,sys,tempfile,time,zipfile
from urllib.request import urlopen
from urllib.error import URLError
from scenario_fixture import dataset,assert_expected

def check(file,root,prior=None):
    binary=hashlib.sha256(file.read_bytes()).hexdigest()
    if binary!=file.with_suffix(file.suffix+".sha256").read_text().split()[0]:
        raise ValueError("Unexpected Windows binary digest")
    dist=root/"Extracted"
    with zipfile.ZipFile(file) as z:
        z.extractall(dist)
    profile=root/"Local profile"
    profile.mkdir()
    app=profile/"Programs"/"Flowstack"
    db=profile/"Flowstack"/"workspace.sqlite3"
    env=dict(os.environ,LOCALAPPDATA=str(profile),PATH=os.environ["SYSTEMROOT"]+"\\System32",
             PYTHONPATH="",PYTHONHOME="",HTTP_PROXY="http://127.0.0.1:1",HTTPS_PROXY="http://127.0.0.1:1",
             NO_PROXY="127.0.0.1,localhost")
    def invoke(path,*args,stdin=None,ok=True):
        cmd=[str(path),*map(str,args)]
        run=subprocess.run(cmd,input=stdin,capture_output=True,cwd=root,env=env,timeout=130,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        if ok and run.returncode:raise RuntimeError(str((path.name,run.returncode,run.stderr[:1200])))
        if not ok:
            assert run.returncode!=0
            return
        return run.stdout
    def cli(*args,store=db,ok=True):
        out=invoke(app/"Flowstack-CLI.exe","--db",store,*args,ok=ok)
        return json.loads(out) if ok else None
    def launch(label):
        report=root/(label+".json")
        started=time.perf_counter()
        try:
            invoke(app/"Flowstack.exe","--smoke-report",report)
        except RuntimeError:
            if report.exists():print(report.read_text())
            raise
        elapsed=time.perf_counter()-started
        observed=json.loads(report.read_text())
        assert observed["loaded"] and db.parent==Path(observed["profile"])
        assert observed["url"].startswith("http://127.0.0.1:")
        try:
            urlopen(observed["url"],timeout=2)
        except URLError:
            pass
        else:
            raise AssertionError("Desktop server still accepting connections")
        return dict(launch_to_exit_seconds=round(elapsed,3),revision=observed["revision"])
    assert json.loads(invoke(dist/"install.cmd"))["action"]=="installed"
    doc=json.loads((app/"build.json").read_bytes())
    clean=launch("clean")
    assert not cli("state")["rows"]
    example=root/"مثال أول.json"
    example.write_text(json.dumps(dataset(),ensure_ascii=False),encoding="utf8")
    assert cli("ingest",example,"--approve")["accepted"]==35
    snapshot=cli("state")
    restart=launch("restart")
    assert snapshot==cli("state")
    args=json.dumps(dict(product="Travel mug",language="ar",brand="Atlas",as_of="2026-12-16"))
    result=cli("call","diagnose",args)
    assert_expected("diagnose",result,"ar")
    cli("call","feedback",json.dumps(dict(message="unauthorized")),ok=False)
    assert snapshot==cli("state")
    backup=root/"archive.json"
    assert cli("backup",backup)["ok"]
    repaired=root/"restore.sqlite"
    assert cli("ingest",backup,"--approve",store=repaired)["accepted"]==35
    assert cli("call","diagnose",args,store=repaired)==result
    assert cli("state",store=repaired)["collection"]!=snapshot["collection"]
    requests=[dict(id=0,method="initialize",params={"protocolVersion":"2025-06-18"}),
              dict(method="notifications/initialized"),
              dict(id=1,method="tools/call",params={"name":"diagnose","arguments":json.loads(args)})]
    messages=b"".join(json.dumps(dict(jsonrpc="2.0",**msg)).encode()+b"\n" for msg in requests)
    mcp=invoke(app/"Flowstack-MCP.exe","--db",db,stdin=messages)
    assert json.loads(mcp.splitlines()[-1])["result"]["structuredContent"]==result
    # An unrelated file must disallow replacement. Stage it only inside the throwaway install.
    extra=app/"unmanaged.txt"
    extra.write_text("keep")
    invoke(dist/"install.cmd",ok=False)
    assert extra.read_text()=="keep" and snapshot==cli("state")
    extra.unlink()
    assert json.loads(invoke(dist/"install.cmd"))["action"]=="upgraded"
    upgraded=launch("upgraded")
    assert snapshot==cli("state")
    before=db.read_bytes()
    assert json.loads(invoke(dist/"remove.cmd"))["action"]=="removed"
    assert not app.exists() and db.read_bytes()==before and backup.is_file()
    previous=None
    if prior:
        old=root/"Earlier"
        if hashlib.sha256(prior.read_bytes()).hexdigest()!=prior.with_suffix(prior.suffix+".sha256").read_text().split()[0]:
            raise ValueError("Unexpected earlier archive digest")
        with zipfile.ZipFile(prior) as z:
            z.extractall(old)
        assert json.loads(invoke(old/"install.cmd"))["action"]=="installed"
        previous=json.loads((app/"build.json").read_bytes())["revision"]
        assert previous!=doc["revision"]
        prior_db=profile/"Flowstack"/"older.sqlite3"
        assert cli("ingest",example,"--approve",store=prior_db)["accepted"]==35
        old_result=cli("call","diagnose",args,store=prior_db)
        assert json.loads(invoke(dist/"install.cmd"))["action"]=="upgraded"
        assert json.loads((app/"build.json").read_bytes())["revision"]==doc["revision"]
        assert old_result==cli("call","diagnose",args,store=prior_db)
        assert json.loads(invoke(dist/"remove.cmd"))["action"]=="removed"
        assert prior_db.exists() and db.read_bytes()==before
    return dict(artifact=file.name,sha256=binary,revision=doc["revision"],host=platform.platform(),
                profile="disposable Windows profile with no Python or user tools on PATH",
                rendering="bundled desktop host with installed Edge headless and external DNS disabled",
                clean=clean,restart=restart,upgrade_same_build=upgraded,upgraded_from=previous,
                restore="35 observations, Arabic result equal, new identity",
                mcp="read-only stdio agrees with CLI",unmanaged_file="upgrade refused",
                uninstall="removed binaries, preserved database and backup")

if __name__=="__main__":
    if not __debug__:raise RuntimeError("Assertions must be enabled")
    archive=Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(dir=archive.parent,ignore_cleanup_errors=True) as folder:
        report=check(archive,Path(folder),Path(sys.argv[2]).resolve() if len(sys.argv)>2 else None)
    archive.with_suffix(".test.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(json.dumps(report))
