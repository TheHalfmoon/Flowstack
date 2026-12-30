"""Owned subprocess for the WKWebView app. A closed parent pipe requests shutdown."""
import os,sys,threading
if sys.version_info<(3,11):
    raise SystemExit("Python 3.11 or newer is required")
from app import default_db,serve,Store

def main():
    os.umask(0o077)
    with serve(Store(default_db())) as server:
        def guard():
            sys.stdin.buffer.read(1)
            server.shutdown()
        threading.Thread(target=guard,daemon=True).start()
        print(f"http://127.0.0.1:{server.server_port}/",flush=True)
        server.serve_forever(poll_interval=.1)

if __name__=="__main__":
    main()
