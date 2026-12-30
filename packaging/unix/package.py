"""Build an offline Linux package or a local macOS application on its native OS."""
import argparse,gzip,hashlib,json,os,platform,plistlib,shutil,subprocess,sys,tarfile,tempfile
from pathlib import Path
from installer import RECEIPT,inventory

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parents[1]
CONTRACT="docs/flowstack/deep-rea/mcp-contracts.json"
LICENSE="third_party/opencreative/LICENSE"

def copy(src,dst,executable=False):
    dst.parent.mkdir(parents=True,exist_ok=True)
    dst.write_bytes(src.read_bytes())
    dst.chmod(0o755 if executable else 0o644)

def macos(payload,runtime):
    app=payload/"Flowstack.app"
    contents=app/"Contents"
    binary=contents/"MacOS"/"Flowstack"
    binary.parent.mkdir(parents=True,exist_ok=True)
    plist=dict(CFBundleDisplayName="Flowstack",CFBundleExecutable="Flowstack",CFBundleName="Flowstack",
               CFBundleIdentifier="local.flowstack.desktop",CFBundlePackageType="APPL",
               CFBundleShortVersionString="2.0.0",CFBundleVersion="2",LSMinimumSystemVersion="13.0",
               NSHighResolutionCapable=True,NSAppTransportSecurity={"NSAllowsLocalNetworking":True})
    (contents/"Info.plist").write_bytes(plistlib.dumps(plist))
    subprocess.run(["xcrun","swiftc","-swift-version","5","-O","-target",platform.machine()+"-apple-macosx13.0",
                    "-framework","AppKit","-framework","WebKit",str(HERE/"Flowstack.swift"),"-o",str(binary)],check=True)
    # The local ad hoc signature carries no developer identity or notarization.
    subprocess.run(["codesign","--force","--sign","-",str(app)],check=True)
    subprocess.run(["codesign","--verify","--strict",str(app)],check=True)

def build(out,source=SOURCE,version="2.0.0-local"):
    if sys.version_info<(3,11) or sys.platform not in ("linux","darwin"):
        raise SystemExit("Use Python 3.11+ on Linux or macOS")
    out.mkdir(exist_ok=True,parents=True)
    name="Flowstack-"+("macOS" if sys.platform=="darwin" else "Linux")
    target=out/(name+".tar.gz")
    with tempfile.TemporaryDirectory() as work:
        folder=Path(work)/name
        payload=folder/"payload"
        runtime=payload/"runtime"
        if sys.platform=="darwin":
            runtime=payload/"Flowstack.app"/"Contents"/"Resources"/"runtime"
        for pattern in ("*.py","*.js","*.css","index.html",CONTRACT,LICENSE):
            for src in sorted(source.glob(pattern)):
                if src.is_symlink() or not src.is_file():
                    raise ValueError("unexpected runtime path")
                copy(src,runtime/src.relative_to(source))
        for required in ["app.py","engine.py","index.html",CONTRACT,LICENSE]:
            if not (runtime/required).is_file():raise ValueError("missing "+required)
        copy(HERE/"flowstack",payload/"flowstack",True)
        copy(HERE/"installer.py",folder/"installer.py")
        copy(HERE/"README.md",folder/"README.md")
        copy(HERE/"mac_host.py",runtime/"mac_host.py")
        if sys.platform=="darwin":macos(payload,runtime)
        files=inventory(payload)
        record=dict(product="Flowstack",version=version,platform=sys.platform,files=files)
        (payload/RECEIPT).write_text(json.dumps(record,sort_keys=True,indent=2)+"\n",encoding="utf8")
        with target.open("wb") as stream, gzip.GzipFile(fileobj=stream,filename="",mode="wb",mtime=0) as z:
            with tarfile.open(fileobj=z,mode="w",format=tarfile.GNU_FORMAT) as archive:
                for path in [folder,*sorted(folder.rglob("*"))]:
                    info=archive.gettarinfo(str(path),arcname=path.relative_to(work).as_posix())
                    info.mtime=info.uid=info.gid=0
                    info.uname=info.gname=""
                    if path.is_dir():
                        info.mode=0o755
                        archive.addfile(info)
                    else:
                        with path.open("rb") as source_file:archive.addfile(info,source_file)
    return target

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    result=build(parser.parse_args().out)
    print(result,hashlib.sha256(result.read_bytes()).hexdigest())
