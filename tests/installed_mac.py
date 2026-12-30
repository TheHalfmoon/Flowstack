"""Qualify the installed app against a disposable, initially nonexistent profile."""
import json, os, sqlite3, subprocess, sys, tempfile
from contextlib import closing
from pathlib import Path

def main(app):
    if sys.platform!="darwin":
        raise SystemExit("This check requires macOS")
    host=app/"Contents"/"MacOS"/"Flowstack"
    subprocess.run(["codesign","--verify","--strict",str(app)],check=True)
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder).resolve()/"new-profile"
        session=subprocess.run([str(host),"--verify-window"],check=True,timeout=75,text=True,
            env=dict(os.environ,FLOWSTACK_WINDOW_TEST_ROOT=str(root),FLOWSTACK_WINDOW_TEST_PYTHON=sys.executable),stdout=subprocess.PIPE)
        print(session.stdout)
        db=root/"Flowstack"/"workspace.sqlite3"
        assert "PASS Flowstack WKWebView" in session.stdout, (
            f"Profile created={root.is_dir()}, database created={db.is_file()}")
        assert db.is_file()
        with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as connection:
            revision,document=connection.execute("SELECT rev,document FROM desk").fetchone()
            state=json.loads(document)
            assert revision==2 and state["demo"] and len(state["rows"])==66
            assert connection.execute("PRAGMA integrity_check").fetchone()==("ok",)

if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())
