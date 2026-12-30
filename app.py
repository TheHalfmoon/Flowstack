"""Flowstack. Run python app.py or python app.py --stdio --db PATH."""
import argparse,json,mimetypes,os,sqlite3,sys,webbrowser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from socketserver import TCPServer
from engine import HERE,TOOLS,Store,Conflict,encode,mutates

from ledger import decode
from urllib.parse import parse_qs
from pathlib import Path
LIMIT=46*1024*1024

def default_db():
    root=Path(os.environ.get("LOCALAPPDATA",Path.home()/"Library"/"Application Support" if sys.platform=="darwin" else Path.home()/".local"/"share"))/"Flowstack"
    root.mkdir(parents=True,exist_ok=True)
    return str(root/"workspace.sqlite3")

class Protocol:
    def __init__(self,store,allow_writes=False):
        self.store=store;self.allow_writes=allow_writes
        token=store.request("token")
        self.rev=token["revision"];self.collection=token["collection"];self.phase=0
    def dispatch(self,msg):
        reply={"jsonrpc":"2.0","id":msg.get("id") if isinstance(msg,dict) else None}
        def fail(n,s):return dict(reply,error={"code":n,"message":s})
        if not isinstance(msg,dict) or msg.get("jsonrpc")!="2.0" or not isinstance(msg.get("method"),str):
            return fail(-32600,"Invalid Request")
        method=msg["method"];args=msg.get("params",{})
        if "id" not in msg:
            if method=="notifications/initialized" and self.phase==1:self.phase=2
            return None
        if method=="tools/call" and (not isinstance(args,dict) or not isinstance(args.get("name"),str) or not isinstance(args.get("arguments",{}),dict)):
            return fail(-32602,"Expected name and arguments")
        if method not in ("initialize","ping") and self.phase!=2:return fail(-32002,"Initialize the session first")
        if not isinstance(args,dict):return fail(-32602,"Expected object")
        if method=="initialize":
            if self.phase:return fail(-32600,"Already initialized")
            self.phase=1
            versions=("2025-11-25","2025-06-18","2025-03-26","2024-11-05")
            version=args.get("protocolVersion")
            out=dict(protocolVersion=version if version in versions else versions[0],capabilities={"tools":{}},
                serverInfo={"name":"flowstack-local","version":"2.0.0"},
                instructions="Local analysis. New databases are empty. Local changes require operator write access. Check resource flowstack://collection for demo and revision. Restart this connection after any concurrent change.")
        elif method=="ping":out={}
        elif method=="resources/list":
            out={"resources":[dict(uri="flowstack://collection",name="Collection status",mimeType="application/json")]}
        elif method=="resources/read":
            if args.get("uri")!="flowstack://collection":return fail(-32002,"Unknown resource")
            try:v=self.store.request("state",dict(collection=self.collection,revision=self.rev))
            except Conflict:return fail(-32001,"Stale collection. Restart this connection.")
            out=dict(contents=[dict(uri=args["uri"],mimeType="application/json",text=encode({k:v[k] for k in ("revision","demo","collection","as_of")}))])
        elif method=="tools/list":out={"tools":TOOLS}
        elif method=="tools/call":
            name=args.get("name");a=args.get("arguments",{})
            if not isinstance(name,str) or not name or not isinstance(a,dict):
                return fail(-32602,"Expected a tool name and object arguments")
            try:
                result=self.store.request("call",dict(collection=self.collection,revision=self.rev,name=name,arguments=a,approve=self.allow_writes))
                if mutates(name,a):self.rev+=1
                out={"structuredContent":result,"content":[{"type":"text","text":encode(result)}],"isError":False}
            except (ValueError,TypeError,sqlite3.Error) as exc:
                out={"isError":True,"content":[{"type":"text","text":str(exc)}]}
        else:return fail(-32601,"Method not found")
        if method=="initialize":out["capabilities"]["resources"]={}
        return dict(reply,result=out)

def stdio(store,allow_writes=False):
    protocol=Protocol(store,allow_writes)
    for raw in sys.stdin.buffer:
        try:
            if len(raw)>LIMIT:raise ValueError("Request too large")
            result=protocol.dispatch(decode(raw))
        except (ValueError,RecursionError):
            result={"jsonrpc":"2.0","id":None,"error":{"code":-32700,"message":"Parse error"}}
        if result is not None:
            sys.stdout.buffer.write(encode(result).encode("utf8")+b"\n");sys.stdout.buffer.flush()

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,data,status=200,mime="application/json; charset=utf-8",download=None):
        body=data if isinstance(data,bytes) else encode(data).encode("utf8")
        self.send_response(status)
        self.send_header("Content-Type",mime)
        if download:self.send_header("Content-Disposition",'attachment; filename="'+download+'"')
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Cross-Origin-Resource-Policy","same-origin")
        self.send_header("Content-Security-Policy","default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers();self.wfile.write(body)
    def process(self,write):
        host="127.0.0.1:"+str(self.server.server_port)
        origin=self.headers.get("Origin")
        if self.headers.get("Host")!=host or (origin!=None and origin!="http://"+host) or self.headers.get("Sec-Fetch-Site")=="cross-site":
            return self.reply({"error":"Local origin required"},403)
        path=self.path.split("?",1)[0]
        files={"/":"index.html","/index.html":"index.html","/style.css":"style.css","/ui.js":"ui.js","/studio.js":"studio.js","/studio.css":"studio.css","/offline_export.js":"offline_export.js","/desk.js":"desk.js","/desk.css":"desk.css"}
        try:
            if not write and path in ("/backup","/weekly-en","/weekly-ar"):
                q=parse_qs(self.path.partition("?")[2])
                token=dict(revision=int(q.get("rev",["0"])[0]),collection=q.get("collection",[""])[0])
                if path=="/backup":return self.reply(self.server.store.request("backup",token))
            if not write and path in ("/weekly-en","/weekly-ar"):
                from report import render
                view=self.server.store.request("report",token)
                lang=path[-2:]
                return self.reply(render(view,lang).encode("utf8"),mime="text/html; charset=utf-8",
                    download=f'flowstack-{view["as_of"]}-{lang}.html')
            if not write and path in files:
                f=HERE/files[path]
                mime={".html":"text/html",".css":"text/css",".js":"application/javascript"}[f.suffix]
                return self.reply(f.read_bytes(),mime=mime+"; charset=utf-8")
            if path not in (("/call","/preview","/ingest","/demo","/removal") if write else ("/state","/backup")):
                return self.reply({"error":"Unknown route"},404)
            data=None
            if write:
                if self.headers.get_content_type()!="application/json":return self.reply({"error":"Expected JSON"},415)
                n=int(self.headers.get("Content-Length","0"))
                if n<1 or n>LIMIT:return self.reply({"error":"Request exceeds size limit or is empty"},413)
                data=decode(self.rfile.read(n))
                if not isinstance(data,dict):raise ValueError("Expected object")
                if "collection" not in data:raise Conflict("Refresh workspace identity")
            return self.reply(self.server.store.request(path[1:],data))
        except Conflict as exc:return self.reply({"error":str(exc)},409)
        except (ValueError,TypeError,RecursionError) as exc:return self.reply({"error":str(exc)},400)
        except (sqlite3.Error,OSError):return self.reply({"error":"Local storage unavailable"},503)
    def do_GET(self):self.process(False)
    def do_POST(self):self.process(True)

class LoopbackServer(ThreadingHTTPServer):
    def server_bind(self):
        # HTTPServer reverse-resolves the address before we can announce the
        # port to the desktop host. Our only origin is the numeric loopback.
        TCPServer.server_bind(self)
        self.server_name,self.server_port=self.server_address[:2]

def serve(store,port=0):
    server=LoopbackServer(("127.0.0.1",port),Handler)
    server.store=store
    return server

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--allow-writes",action="store_true")
    ap.add_argument("--stdio",action="store_true")
    ap.add_argument("--db",default=None)
    ap.add_argument("--port",type=int,default=0)
    ap.add_argument("--open",action="store_true")
    args=ap.parse_args()
    store=Store(args.db or default_db())
    if args.stdio:stdio(store,args.allow_writes)
    else:
        with serve(store,args.port) as server:
            url=f"http://127.0.0.1:{server.server_port}/"
            print(f"Flowstack · {url}  (Ctrl+C to stop)",flush=True)
            if args.open:webbrowser.open(url)
            try:server.serve_forever()
            except KeyboardInterrupt:pass
