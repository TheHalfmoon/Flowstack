"""Explicit opt-in. The live test binds only an ephemeral IPv4 loopback port."""

import asyncio
import base64
import hashlib
import os
import secrets
from datetime import timedelta
from unittest import skipUnless
from urllib.parse import parse_qs, urlsplit

from django.conf import settings
from django.test import Client, LiveServerTestCase, override_settings
from django.utils.timezone import now
from oauth2_provider.models import Application

from .models import Membership, Organization, Receipt, Workspace
from .services import ingest
from .test_core import identity, row

RUN = os.environ.get("FLOW_TEST_MCP_SDK") == "1" and settings.TEST


@skipUnless(RUN, "Enable the loopback SDK check with FLOW_TEST_MCP_SDK=1 in test settings")
@override_settings(MEDIA_URL="https://unused.invalid/media/")
class OfficialClientTest(LiveServerTestCase):
    host = "127.0.0.1"
    port = 0

    def workspace(self, name, hook):
        user = identity(name)
        workspace = Workspace.objects.create(
            name=name, owner=user, domain="example.invalid", until=now()+timedelta(days=1),
            organization=Organization.objects.create(name=name),
        )
        Membership.objects.create(workspace=workspace, user=user, role="owner")
        ingest(user, workspace.pk, [row(hook)], 1)
        return workspace

    def authorize(self, workspace, app, scope="read"):
        # Exercise the consent form through Django's signed-in browser fixture.
        # The registered callback is inspected locally and is never followed.
        browser = Client(enforce_csrf_checks=True, HTTP_HOST=urlsplit(self.live_server_url).netloc)
        browser.force_login(workspace.owner)
        verifier, state = secrets.token_urlsafe(48), secrets.token_urlsafe()
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        params = {
            "response_type": "code", "client_id": app.client_id, "redirect_uri": app.redirect_uris,
            "code_challenge_method": "S256", "code_challenge": challenge.decode().rstrip("="),
            "resource": self.live_server_url + "/mcp/", "scope": scope, "state": state,
        }
        consent = browser.get("/oauth/authorize/", params)
        self.assertEqual(consent.status_code, 200)
        callback = browser.post("/oauth/authorize/", {
            "nonce": consent.context["nonce"], "decision": "allow", "workspace": workspace.pk,
            "csrfmiddlewaretoken": browser.cookies[settings.CSRF_COOKIE_NAME].value,
        })
        self.assertEqual(callback.status_code, 302)
        parts = urlsplit(callback.url)
        self.assertEqual(parts._replace(query="").geturl(), app.redirect_uris)
        query = parse_qs(parts.query)
        self.assertEqual(query["state"], [state])
        self.assertEqual(query["iss"], [self.live_server_url])
        return {
            "client_id": app.client_id, "redirect_uri": app.redirect_uris, "code_verifier": verifier,
            "resource": params["resource"], "grant_type": "authorization_code", "code": query["code"][0],
        }

    async def exercise(self, exchange, cases=None):
        import httpx
        from mcp import ClientSession, McpError
        from mcp.client.streamable_http import streamable_http_client

        endpoint = exchange["resource"]
        async with httpx.AsyncClient(
            base_url=self.live_server_url, trust_env=False, follow_redirects=False, timeout=8,
        ) as http:
            initial = await http.post("/mcp/", json={})
            self.assertEqual(initial.status_code, 401)
            metadata = "/.well-known/oauth-protected-resource/mcp/"
            self.assertIn(self.live_server_url + metadata, initial.headers["www-authenticate"])
            self.assertEqual((await http.get(metadata)).json()["resource"], endpoint)
            issuer = (await http.get("/.well-known/oauth-authorization-server")).json()
            self.assertEqual(issuer["issuer"], self.live_server_url)
            self.assertEqual(issuer["token_endpoint"], self.live_server_url + "/oauth/token/")
            response = await http.post("/oauth/token/", data=exchange)
            self.assertEqual(response.status_code, 200)
            tokens = response.json()
            self.assertEqual(set(tokens["scope"].split()), {"read", "write"} if cases else {"read"})
            http.headers["Authorization"] = "Bearer " + tokens["access_token"]
            async with streamable_http_client(endpoint, http_client=http) as (read, write, _):
                async with ClientSession(read, write) as session:
                    info = await session.initialize()
                    self.assertEqual(info.protocolVersion, "2025-11-25")
                    self.assertEqual(info.serverInfo.name, "Flowstack")
                    tools = {t.name for t in (await session.list_tools()).tools}
                    self.assertIn("research", tools)
                    if cases:
                        from .test_catalog import HELD, facts
                        self.assertEqual({k for k, _ in cases} - tools, HELD)
                        self.assertEqual(tools - {k for k, _ in cases}, {"monitor_changes", "export_comparisons"})
                        for name, args in cases:
                            if name in HELD:
                                with self.assertRaises(McpError):
                                    await session.call_tool(name, args)
                                continue
                            with self.subTest(name=name):
                                reply = await session.call_tool(name, args)
                                self.assertFalse(reply.isError)
                                facts(name, reply.structuredContent)
                        for name in ["monitor_changes", "export_comparisons"]:
                            result = await session.call_tool(name, {"language": "ar"})
                            self.assertTrue(result.structuredContent["items"])
                        return
                    self.assertNotIn("bookmark", tools)
                    result = await session.call_tool("research", {})
                    self.assertFalse(result.isError)
                    self.assertTrue(result.structuredContent["evidence"])
                    self.assertIn("Selected opening", str(result.structuredContent))
                    self.assertNotIn("Other opening", str(result.structuredContent))
                    with self.assertRaises(McpError) as denied:
                        await session.call_tool("bookmark", {})
                    self.assertEqual(denied.exception.error.code, -32602)

            del http.headers["Authorization"]
            revoked = await http.post("/oauth/revoke/", data={
                "client_id": exchange["client_id"], "token": tokens["access_token"],
            })
            self.assertEqual(revoked.status_code, 200)
            denied = await http.post("/mcp/", json={"jsonrpc": "2.0", "id": 7, "method": "tools/list"},
                                     headers={"Authorization": "Bearer " + tokens["access_token"]})
            self.assertEqual(denied.status_code, 401)

    def test_catalog_over_streamable_http(self):
        from .test_catalog import catalog_inputs
        from .services import start
        user = identity("catalog")
        workspace = start(user, "Catalog", "example.invalid")
        records, cases = catalog_inputs()
        ingest(user, workspace.pk, records, 7)
        app = Application.objects.create(
            name="SDK catalog", client_type=Application.CLIENT_PUBLIC,
            authorization_grant_type=Application.GRANT_AUTHORIZATION_CODE,
            redirect_uris="https://client.example.org/return",
        )
        with self.settings(PUBLIC_ORIGIN=self.live_server_url):
            exchange = self.authorize(workspace, app, "read write")
            asyncio.run(asyncio.wait_for(self.exercise(exchange, cases), timeout=180))
        self.assertEqual(Receipt.objects.filter(workspace=workspace, surface="mcp", settled=True).count(), 75)

    def test_read_scope_over_streamable_http(self):
        workspace = self.workspace("selected", "Selected opening")
        other = self.workspace("control", "Other opening")
        app = Application.objects.create(
            name="SDK fixture", client_type=Application.CLIENT_PUBLIC,
            authorization_grant_type=Application.GRANT_AUTHORIZATION_CODE,
            redirect_uris="https://client.example.org/return",
        )
        with self.settings(PUBLIC_ORIGIN=self.live_server_url):
            exchange = self.authorize(workspace, app)
            asyncio.run(asyncio.wait_for(self.exercise(exchange), timeout=30))
        receipt = Receipt.objects.get(workspace=workspace, surface="mcp")
        self.assertTrue(receipt.settled)
        self.assertEqual(receipt.operation, "research")
        self.assertIn("mcp", receipt.meters)
        self.assertFalse(Receipt.objects.filter(workspace=other).exists())
