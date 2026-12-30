"""Reproducible Windows x64 bundle. Run from the checkout with MinGW g++ on PATH."""
import argparse,hashlib,json,shutil,subprocess,tempfile,urllib.request,zipfile
from pathlib import Path
from install import fingerprint

BASE=Path(__file__).resolve().parent
ROOT=BASE.parent
URL="https://www.python.org/ftp/python/3.14.7/python-3.14.7-embed-amd64.zip"
# https://www.python.org/downloads/release/python-3147/ Windows embeddable package (64-bit).
DIGEST="d297e5ff019966817ad8502465176139f2d3d840fa4ed84b13bed399a6ab1f15"
ARCHIVE="Flowstack-Windows-x64.zip"

def write_zip(root,dest):
    with zipfile.ZipFile(dest,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for path in sorted(root.rglob("*")):
            if path.is_file():
                info=zipfile.ZipInfo(path.relative_to(root).as_posix(),date_time=(2026,1,1,0,0,0))
                info.create_system=0
                info.external_attr=32
                z.writestr(info,path.read_bytes(),compress_type=zipfile.ZIP_DEFLATED)

def assemble(folder,dest,revision):
    payload=folder/"Flowstack"
    runtime=payload/"runtime"
    runtime.mkdir(parents=True)
    embed=dest/URL.split("/")[-1]
    if not embed.exists():
        with urllib.request.urlopen(URL,timeout=60) as source:
            raw=source.read()
        if hashlib.sha256(raw).hexdigest()!=DIGEST:
            raise ValueError("Runtime digest mismatch")
        embed.write_bytes(raw)
    if hashlib.sha256(embed.read_bytes()).hexdigest()!=DIGEST:
        raise ValueError("Unexpected Python archive")
    with zipfile.ZipFile(embed) as z:
        z.extractall(runtime)
    (runtime/"python314._pth").write_bytes(b"python314.zip\r\n.\r\n..\r\n")
    for pattern in ("*.py","*.js","*.css","index.html","example.json"):
        for src in sorted(ROOT.glob(pattern)):
            shutil.copyfile(src,payload/src.name)
    for rel in ("docs/flowstack/deep-rea/mcp-contracts.json","third_party/opencreative/LICENSE"):
        target=payload/rel
        target.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(ROOT/rel,target)
    shutil.copyfile(BASE/"desktop.py",payload/"desktop.py")
    cxx=shutil.which("g++")
    if not cxx: raise RuntimeError("MinGW-w64 g++ is required")
    for gui,exe in ((False,"Flowstack-CLI.exe"),(True,"Flowstack.exe")):
        subprocess.run([cxx,"-std=c++17","-O2","-Wall","-static","-s","-Wl,--no-insert-timestamp",
                        "-municode",*(["-DWINDOW","-mwindows"] if gui else []),"launcher.cpp","-o",str(payload/exe)],
                       cwd=BASE,check=True)
    for name in ("Flowstack-Server.exe","Flowstack-MCP.exe"):
        shutil.copyfile(payload/"Flowstack-CLI.exe",payload/name)
    shutil.copyfile(BASE/"install.py",folder/"install.py")
    for action in ("install","remove"):
        (folder/(action+".cmd")).write_text('@echo off\n"%~dp0Flowstack\\runtime\\python.exe" -I -B -X utf8 "%~dp0install.py" '+action+' %*\nif errorlevel 1 exit /b 1\n',encoding="ascii")
    shutil.copyfile(BASE/"Windows.md",folder/"Read me.md")
    shutil.copyfile(BASE/"Windows.md",payload/"Read me.md")
    doc=dict(product="Flowstack-Windows-x64",revision=revision,python_url=URL,
             python_archive_sha256=DIGEST,files=fingerprint(payload))
    (payload/"build.json").write_text(json.dumps(doc,sort_keys=True,indent=2),encoding="utf8")
    result=dest/ARCHIVE
    write_zip(folder,result)
    sha=hashlib.sha256(result.read_bytes()).hexdigest()
    (dest/(ARCHIVE+".sha256")).write_text(sha+"  "+ARCHIVE+"\n",encoding="ascii")
    print(json.dumps(dict(path=str(result),revision=revision,bytes=result.stat().st_size,sha256=sha)))

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("output",type=Path)
    args=ap.parse_args()
    dest=args.output.resolve()
    dest.mkdir(exist_ok=True,parents=True)
    revision="unversioned-local-build"
    if (ROOT/".git").exists():
        revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
        if subprocess.check_output(["git","status","--porcelain"],cwd=ROOT):
            revision+="-dirty"
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        assemble(Path(tmp),dest,revision)
