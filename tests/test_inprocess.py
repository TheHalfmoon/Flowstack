"""Compare all three adapters without a socket, subprocess, MCP SDK or disk fixture.

This is supplementary coverage. tests/clients.py retains live SDK and transport checks.
"""
from contextlib import ExitStack
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from uuid import uuid4

import app
import cli
from clients import seed, cases, facts
from engine import TOOLS, encode
from test_media import _record


class Request:
    """A stream pair for the standard HTTP parser and response writer."""
    def __init__(self, payload):
        data=encode(payload).encode()
        self.received=io.BytesIO()
        self.request=(b"POST /call HTTP/1.0\r\nHost: 127.0.0.1:8111\r\nContent-Type: application/json\r\n"
                      + f"Content-Length: {len(data)}\r\n\r\n".encode()+data)
    def makefile(self,mode,*args):
        if mode!="rb":raise ValueError("Unexpected HTTP stream")
        return io.BytesIO(self.request)
    def sendall(self,data):
        self.received.write(data)
    def answer(self,store):
        app.Handler(self,("127.0.0.1",8000),SimpleNamespace(server_port=8111,store=store))
        head,body=self.received.getvalue().split(b"\r\n\r\n",1)
        if b" 200 " not in head.splitlines()[0]:raise AssertionError((head,body))
        return json.loads(body)


class Clients(unittest.TestCase):
    def test_all_operations(self):
        with ExitStack() as scope:
            connect=sqlite3.connect
            profiles=["file:fs-"+uuid4().hex+"?mode=memory&cache=shared" for _ in range(3)]
            for key in profiles:scope.callback(connect(key,uri=True).close)
            def ram(path,*args,**kw):
                self.assertIn(str(path),profiles)
                return connect(str(path),*args,uri=True,**kw)
            scope.enter_context(patch.object(sqlite3,"connect",ram))
            mcp,web,terminal=map(seed,profiles)
            rows=mcp.request("state")["rows"]
            leader=rows[0]
            ad=next(x for x in rows if x["raw_id"]=="bounded")
            known={r["id"] for r in rows}|{ad["first_id"]}
            attachment=encode(dict(_record(),observation=leader["id"])).encode()
            choices=list(cases(leader,ad["id"]))
            self.assertCountEqual([n for n,_ in choices],[t["name"] for t in TOOLS])
            def wire(id,method,**kwargs):
                return encode(dict(jsonrpc="2.0",id=id,method=method,params=kwargs))
            messages=[wire(0,"initialize",protocolVersion="2025-11-25"),
                      encode(dict(jsonrpc="2.0",method="notifications/initialized"))]
            messages.extend(wire(i,"tools/call",name=n,arguments=a) for i,(n,a) in enumerate(choices,1))
            scope.enter_context(patch.dict(os.environ,FLOWSTACK_MEDIA="memory-bundle"))
            original=Path.read_bytes
            original_is_file=Path.is_file
            scope.enter_context(patch.object(Path,"is_file",lambda p,*a,**kw:p.parent==Path("memory-bundle") or original_is_file(p,*a,**kw)))
            original_stat=Path.stat
            def fake(p,*a,**kw):
                if p.parent==Path("memory-bundle"):
                    return SimpleNamespace(st_size=len(attachment),st_mode=0o100600)
                return original_stat(p,*a,**kw)
            scope.enter_context(patch.object(Path,"stat",fake))
            scope.enter_context(patch.object(Path,"read_bytes",lambda p:attachment if p.parent==Path("memory-bundle") else original(p)))
            def streams(source):
                return SimpleNamespace(buffer=io.BytesIO(source))
            out=streams(b"")
            with patch.object(sys,"stdin",streams(("\n".join(messages)+"\n").encode())),patch.object(sys,"stdout",out):
                app.stdio(mcp,allow_writes=True)
            replies=list(map(json.loads,out.buffer.getvalue().splitlines()))
            self.assertEqual(len(replies),1+len(choices))
            self.assertEqual(replies[0]["result"]["protocolVersion"],"2025-11-25")
            for i,(name,args) in enumerate(choices,1):
                with self.subTest(name=name):
                    self.assertEqual(replies[i]["id"],i)
                    reply=replies[i]["result"]
                    self.assertFalse(reply["isError"],reply)
                    expected=facts(name,reply["structuredContent"])
                    self.assertTrue(set(expected["evidence"])<=known)
                    req=Request(dict(**web.request("token"),approve=True,name=name,arguments=args))
                    self.assertEqual(expected,facts(name,req.answer(web)))
                    out=streams(b"")
                    with patch.object(sys,"argv",["cli.py","--db",terminal.file,"call",name,"-","--approve"]), \
                         patch.object(sys,"stdin",streams(encode(args).encode())),patch.object(sys,"stdout",out):
                        self.assertEqual(cli.main(),0)
                    self.assertEqual(expected,facts(name,json.loads(out.buffer.getvalue())))
            for store in (web,terminal):
                for key in ("settings","journal","observations"):
                    self.assertEqual(mcp.request("backup").get(key),store.request("backup").get(key))
