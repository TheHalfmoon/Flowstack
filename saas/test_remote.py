import base64
import hashlib
import secrets
from urllib.parse import parse_qs, urlencode, urlsplit
from uuid import uuid4

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from oauth2_provider.models import AccessToken, Application, RefreshToken

from .connections import Connection
from .models import Membership
from .services import allowed_tools, start


@override_settings(PUBLIC_ORIGIN="https://testserver")
class RemoteTest(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="remote-fixture", email="fixture" + "@" + "example.invalid",
        )
        EmailAddress.objects.create(
            user=self.user, email=self.user.email, verified=True, primary=True,
        )
        self.work = start(self.user, "Fixture", "example.org")
        self.client.force_login(self.user)
        self.app = Application.objects.create(
            name="Fixture Assistant", client_type=Application.CLIENT_PUBLIC,
            authorization_grant_type=Application.GRANT_AUTHORIZATION_CODE,
            redirect_uris="https://client.example.org/return",
        )
        verifier = secrets.token_urlsafe(48)
        self.query = {
            "client_id": self.app.client_id, "redirect_uri": self.app.redirect_uris,
            "response_type": "code", "state": "round-trip", "code_challenge_method": "S256",
            "code_challenge": base64.urlsafe_b64encode(
                hashlib.sha256(verifier.encode()).digest(),
            ).decode().rstrip("="), "resource": "https://testserver/mcp/", "scope": "read",
        }
        self.payload = {
            "grant_type": "authorization_code", "client_id": self.app.client_id,
            "code_verifier": verifier, "redirect_uri": self.app.redirect_uris,
            "resource": self.query["resource"],
        }

    def consent(self, decision="allow", workspace=None):
        page = self.client.get("/oauth/authorize/", self.query, secure=True)
        self.assertContains(page, self.app.name)
        return self.client.post("/oauth/authorize/", {
            "nonce": page.context["nonce"], "decision": decision, "workspace": workspace or self.work.pk,
        }, secure=True)

    def exchange(self, payload, url="/oauth/token/"):
        return self.client.post(
            url, urlencode(payload), content_type="application/x-www-form-urlencoded", secure=True,
        )

    def authorized(self):
        reply = self.consent()
        self.assertEqual(reply.status_code, 302)
        callback = parse_qs(urlsplit(reply.url).query)
        self.assertEqual(callback["state"], [self.query["state"]])
        self.assertEqual(callback["iss"], ["https://testserver"])
        self.payload["code"] = callback["code"][0]
        tokens = self.exchange(self.payload)
        self.assertEqual(tokens.status_code, 200)
        self.assertEqual(tokens.json()["scope"], self.query["scope"])
        self.assertFalse(AccessToken.objects.exclude(token="").exists())
        self.assertFalse(RefreshToken.objects.exclude(token="").exists())
        return tokens.json()

    def rpc(self, tokens, method, params=None, notification=False, **headers):
        payload = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if not notification:
            payload["id"] = 4
        return self.client.post(
            "/mcp/", payload, secure=True, content_type="application/json",
            headers={"Authorization": "Bearer " + tokens["access_token"], **headers},
        )

    def refresh(self, tokens):
        return self.exchange({
            "grant_type": "refresh_token", "client_id": self.app.client_id,
            "resource": self.query["resource"], "refresh_token": tokens["refresh_token"],
        })

    def test_discovery_and_scope(self):
        initial = self.client.post("/mcp/", secure=True)
        self.assertEqual(initial.status_code, 401)
        self.assertIn("oauth-protected-resource/mcp/", initial["WWW-Authenticate"])
        metadata = self.client.get("/.well-known/oauth-protected-resource/mcp/", secure=True).json()
        self.assertEqual(metadata["resource"], self.query["resource"])
        issuer = self.client.get("/.well-known/oauth-authorization-server", secure=True).json()
        self.assertEqual(issuer["code_challenge_methods_supported"], ["S256"])
        self.assertNotIn("registration_endpoint", issuer)
        self.assertEqual(self.client.get("/mcp/", secure=True).status_code, 405)
        tokens = self.authorized()
        self.assertEqual(self.exchange(self.payload).status_code, 400)
        self.assertEqual(self.rpc(tokens, "initialize", {"protocolVersion": "2025-11-25"}).json()[
            "result"]["protocolVersion"], "2025-11-25")
        self.assertEqual(self.rpc(tokens, "notifications/initialized", notification=True).status_code, 202)
        tools = self.rpc(tokens, "tools/list").json()["result"]["tools"]
        self.assertIn("research", [t["name"] for t in tools])
        self.assertEqual(tools, allowed_tools(self.user, self.work.pk, write=False))
        call = self.rpc(tokens, "tools/call", {"name": "research", "arguments": {}})
        self.assertIn("structuredContent", call.json()["result"])
        invalid = self.rpc(tokens, "tools/call", {"name": "private_local_operation"})
        self.assertEqual(invalid.json()["error"]["code"], -32602)
        self.assertEqual(self.rpc(tokens, "ping", Origin="https://untrusted.invalid").status_code, 403)
        self.assertContains(self.client.get("/connections/", secure=True), self.app.name)
        item = Connection.objects.get()
        self.assertEqual(item.membership.workspace_id, self.work.pk)
        self.client.post("/connections/", {"connection": item.pk}, secure=True)
        self.assertEqual(self.rpc(tokens, "ping").status_code, 401)
        self.assertEqual(self.refresh(tokens).status_code, 400)

    def test_approval_boundary(self):
        for change in (
            {"code_challenge_method": "plain"}, {"resource": "https://other.invalid/mcp/"},
            {"client_id": "unregistered"}, {"redirect_uri": "https://other.invalid/"},
            {"scope": "read extra"},
        ):
            response = self.client.get("/oauth/authorize/", {**self.query, **change}, secure=True)
            self.assertEqual(response.status_code, 400)
        self.assertIn("error=access_denied", self.consent("deny").url)
        self.assertEqual(self.consent(workspace=uuid4()).status_code, 404)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.user)
        self.assertEqual(csrf.post("/oauth/authorize/", {}, secure=True).status_code, 403)
        reply = self.consent()
        code = parse_qs(urlsplit(reply.url).query)["code"][0]
        for change in ({"resource": "https://other.invalid/"}, {"code_verifier": "a" * 50}):
            self.assertEqual(self.exchange({**self.payload, "code": code, **change}).status_code, 400)
        self.assertFalse(Connection.objects.exists())

    def test_rotation_and_replay(self):
        old = self.authorized()
        response = self.refresh(old)
        self.assertEqual(response.status_code, 200)
        latest = response.json()
        self.assertEqual(self.rpc(old, "ping").status_code, 401)
        self.assertEqual(self.rpc(latest, "ping").status_code, 200)
        self.assertEqual(self.refresh(old).status_code, 400)
        self.assertEqual(self.rpc(latest, "ping").status_code, 401)

    def test_oauth_revocation(self):
        tokens = self.authorized()
        revoked = self.exchange({
            "client_id": self.app.client_id, "token": tokens["access_token"],
        }, url="/oauth/revoke/")
        self.assertEqual(revoked.status_code, 200)
        self.assertEqual(self.rpc(tokens, "ping").status_code, 401)
        self.assertEqual(self.refresh(tokens).status_code, 400)

    def test_suspension_and_membership_removal(self):
        tokens = self.authorized()
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        self.assertEqual(self.rpc(tokens, "ping").status_code, 401)
        self.user.is_active = True
        self.user.save(update_fields=["is_active"])
        Membership.objects.filter(user=self.user, workspace=self.work).delete()
        self.assertEqual(self.rpc(tokens, "ping").status_code, 401)
        self.assertEqual(self.refresh(tokens).status_code, 400)

    def test_write_consent_and_target_binding(self):
        self.query["scope"] = "read write"
        tokens = self.authorized()
        tools = self.rpc(tokens, "tools/list").json()["result"]["tools"]
        self.assertEqual(tools, allowed_tools(self.user, self.work.pk, write=True))
        access = AccessToken.objects.get()
        access.resource = ["https://other.invalid/mcp/"]
        access.save(update_fields=["resource"])
        self.assertEqual(self.rpc(tokens, "ping").status_code, 401)
