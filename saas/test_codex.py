"""Codex app-server against a real loopback Django server on a disposable Linux runner."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from queue import Empty, Queue
from threading import Thread

from django.conf import settings
from django.test import LiveServerTestCase, SimpleTestCase, override_settings
from django.utils.timezone import now
from oauth2_provider.models import Application

from engine import TOOLS
from operations import ALIASES
from . import test_client_sdk
from .models import Membership, Receipt, Workspace
from .services import READ, WRITE
from .test_catalog import HELD


class InventoryTest(SimpleTestCase):
    def test_registered_and_hosted_names(self):
        registered = {tool["name"] for tool in TOOLS}
        self.assertEqual((len(TOOLS), len(registered)), (81, 81))
        read = {name for name in registered if ALIASES.get(name, name) in READ}
        write = {name for name in registered if ALIASES.get(name, name) in WRITE}
        self.assertEqual((len(read), len(write)), (59, 14))
        self.assertFalse(read & write)
        self.assertEqual(registered - read - write, HELD)
        self.assertEqual(len(HELD), 8)
        added = {"export_comparisons", "monitor_changes"}
        self.assertFalse(registered & added)
        self.assertEqual(len(read | write | added), 75)


# Observe only the method, status and RPC code. Never retain headers, grants,
# arguments or payloads. This distinguishes a real denial from a client error.
_events = []


def record_http(get_response):
    def wrapped(request):
        if request.path != "/mcp/" or request.method != "POST":
            return get_response(request)
        method = json.loads(request.body).get("method")
        response = get_response(request)
        code = None
        if response.status_code == 200:
            code = json.loads(response.content).get("error", {}).get("code")
        _events.append((method, response.status_code, code))
        return response
    return wrapped


class AppServer:
    def __init__(self, process):
        self.process = process
        self.messages = Queue()
        self.sequence = 0
        Thread(target=self._read, daemon=True).start()

    def _read(self):
        try:
            for line in self.process.stdout:
                self.messages.put(json.loads(line))
        finally:
            self.messages.put(None)

    def send(self, message):
        self.process.stdin.write(json.dumps(message).encode() + b"\n")
        self.process.stdin.flush()

    def rpc(self, method, params, denied=False):
        self.sequence += 1
        self.send({"id": self.sequence, "method": method, "params": params})
        deadline = time.monotonic() + 35
        while True:
            try:
                message = self.messages.get(timeout=max(0, deadline - time.monotonic()))
            except Empty:
                raise AssertionError(f"Codex timed out during {method}") from None
            if message is None:
                raise AssertionError(f"Codex closed stdio during {method}")
            if "id" not in message:
                continue
            if "method" in message or message["id"] != self.sequence:
                raise AssertionError(f"Unexpected app-server request during {method}")
            result = message.get("result", {})
            failure = "error" in message or result.get("isError") is True
            if failure != denied:
                raise AssertionError(f"Unexpected Codex outcome during {method}, denied={denied}")
            return result


@contextmanager
def codex(endpoint, access):
    binary = os.environ["FLOW_CODEX_BIN"]
    with tempfile.TemporaryDirectory() as home:
        env = {
            "HOME": home, "CODEX_HOME": home, "TMPDIR": home, "PATH": "/usr/bin:/bin",
            "XDG_CONFIG_HOME": home, "LANG": "C.UTF-8", "FLOW_TEST_BEARER": access,
        }
        version = subprocess.check_output([binary, "--version"], cwd=home, env=env, timeout=10)
        if version.strip().split()[-1] != b"0.180.0":
            raise AssertionError("Wrong Codex version")
        Path(home, "config.toml").write_text(f"""
model_provider = "fixture"
model = "fixture"
check_for_update_on_startup = false
cli_auth_credentials_store = "file"
mcp_oauth_credentials_store = "file"

[analytics]
enabled = false

[model_providers.fixture]
name = "Disabled"
base_url = "http://127.0.0.1:1/v1"
wire_api = "responses"

[mcp_servers.flowstack]
url = "{endpoint}"
bearer_token_env_var = "FLOW_TEST_BEARER"
required = true
startup_timeout_sec = 20
tool_timeout_sec = 15
""", encoding="utf-8")
        with subprocess.Popen(
            [binary, "app-server", "--listen", "stdio://"], env=env, cwd=home,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        ) as process:
            try:
                server = AppServer(process)
                server.rpc("initialize", {
                    "clientInfo": {"name": "flowstack_test", "title": "Flowstack test", "version": "1"},
                    "capabilities": {"experimentalApi": True, "requestAttestation": False},
                })
                server.send({"method": "initialized"})
                thread = server.rpc("thread/start", {
                    "ephemeral": True, "cwd": home, "approvalPolicy": "never", "sandbox": "read-only",
                })
                yield server, thread["thread"]["id"]
            finally:
                process.terminate()
                try:
                    process.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def load_tests(loader, tests, pattern):
    # The app-server test has its own mandatory, loopback-only workflow job.
    if os.environ.get("FLOW_TEST_CODEX") == "1":
        return tests
    return loader.loadTestsFromTestCase(InventoryTest)



@override_settings(MEDIA_URL="https://unused.invalid/media/",
                   MIDDLEWARE=[__name__ + ".record_http", *settings.MIDDLEWARE])
class CodexTest(LiveServerTestCase):
    host = "127.0.0.1"
    port = 0

    def test_codex_streamable_http(self):
        import httpx
        self.assertTrue(settings.TEST and os.environ.get("FLOW_TEST_CODEX") == "1")
        self.assertEqual(sys.platform, "linux")
        self.assertNotEqual(os.getuid(), 0)
        self.assertEqual({name for _, name in socket.if_nameindex()}, {"lo"})
        fixture = test_client_sdk.OfficialClientTest
        selected = fixture.workspace(self, "selected", "Selected opening")
        control = fixture.workspace(self, "control", "Other opening")
        Membership.objects.create(workspace=control, user=selected.owner, role="analyst")
        app = Application.objects.create(
            name="Codex fixture", client_type=Application.CLIENT_PUBLIC,
            authorization_grant_type=Application.GRANT_AUTHORIZATION_CODE,
            redirect_uris="https://client.example.org/return",
        )
        _events.clear()
        with self.settings(PUBLIC_ORIGIN=self.live_server_url), httpx.Client(
            base_url=self.live_server_url, trust_env=False, timeout=10,
        ) as web:
            exchange = fixture.authorize(self, selected, app)
            response = web.post("/oauth/token/", data=exchange)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["scope"], "read")
            token = response.json()["access_token"]
            with codex(exchange["resource"], token) as (client, thread):
                inventory = client.rpc("mcpServerStatus/list", {
                    "threadId": thread, "serverName": "flowstack", "detail": "toolsAndAuthOnly",
                })
                server, = inventory["data"]
                self.assertEqual(server["name"], "flowstack")
                self.assertIsNone(server["toolsError"])
                tools = {tool["name"] for tool in server["tools"].values()}
                self.assertIn("research", tools)
                self.assertNotIn("bookmark", tools)
                self.assertFalse(tools & HELD)
                self.assertEqual(len(tools), 61)
                self.assertIn(("initialize", 200, None), _events)
                self.assertIn(("tools/list", 200, None), _events)
                call = {"threadId": thread, "server": "flowstack", "tool": "research", "arguments": {}}

                def research(expected):
                    _events.clear()
                    result = client.rpc("mcpServer/tool/call", call, denied=expected != (200, None))
                    self.assertIn(("tools/call", *expected), _events)
                    if expected == (200, None):
                        data = result["structuredContent"]
                        self.assertTrue(data["evidence"])
                        self.assertIn("Selected opening", str(data))
                        self.assertNotIn("Other opening", str(data))

                research((200, None))
                ws = Workspace.objects.filter(pk=selected.pk)
                ws.update(state="past_due", grace=now() + timedelta(days=1))
                research((200, -32029))
                ws.update(state="trial", grace=None)
                research((200, None))
                revoked = web.post("/oauth/revoke/", data={"client_id": app.client_id, "token": token})
                self.assertEqual(revoked.status_code, 200)
                research((401, None))
        receipts = Receipt.objects.filter(surface="mcp")
        self.assertEqual(receipts.count(), 2)
        self.assertEqual(receipts.filter(workspace=selected, operation="research", settled=True).count(), 2)
        self.assertFalse(receipts.filter(workspace=control).exists())
