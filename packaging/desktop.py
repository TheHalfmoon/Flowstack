"""Windows app-window host. The server only lives for the Edge session."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
from app import serve, default_db, Store

def edge_path():
    for root in ("ProgramFiles(x86)", "ProgramFiles", "LocalAppData"):
        if root in os.environ:
            edge = Path(os.environ[root])/"Microsoft/Edge/Application/msedge.exe"
            if edge.is_file():
                return edge
    raise OSError("Microsoft Edge is required for the desktop window. You can use Flowstack-Server.exe --open instead.")

def run(db, smoke):
    profile = Path(db).resolve().parent
    profile.mkdir(parents=True, exist_ok=True)
    with serve(Store(db)) as server:
        worker = threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        url = f"http://127.0.0.1:{server.server_port}/"
        try:
            with tempfile.TemporaryDirectory(prefix="Flowstack-",ignore_cleanup_errors=True) as browser:
                args = [str(edge_path()),"--user-data-dir="+browser,"--no-first-run",
                        "--no-default-browser-check","--disable-background-networking",
                        "--disable-component-update","--disable-background-mode","--disable-sync",
                        "--no-proxy-server","--disable-extensions","--disable-features=msEdgeFirstRunExperience",
                        "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"]
                if smoke:
                    args.extend(["--headless","--disable-gpu","--virtual-time-budget=3000",
                                 "--dump-dom",url])
                    result = subprocess.run(args,capture_output=True,timeout=100,
                                            creationflags=subprocess.CREATE_NO_WINDOW)
                    html = result.stdout.decode("utf8","replace")
                    if result.returncode or 'data-page="studio"' not in html or "<h1>" not in html:
                        raise RuntimeError("Edge failed to render the installed application.")
                    smoke.write_text(json.dumps(dict(loaded=True,url=url,profile=str(profile),
                              revision=server.store.request("version"),edge=str(edge_path()))),encoding="utf8")
                else:
                    subprocess.run([*args,"--app="+url],check=True)
        finally:
            server.shutdown()
            worker.join()

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--db")
    parser.add_argument("--smoke-report",type=Path)
    args=parser.parse_args()
    try:
        run(args.db or default_db(),args.smoke_report)
    except Exception as exc:
        if args.smoke_report:
            args.smoke_report.write_text(json.dumps({"error":str(exc)}),encoding="utf8")
        else:
            ctypes.windll.user32.MessageBoxW(None,str(exc),"Flowstack",0x10)
        sys.exit(1)
