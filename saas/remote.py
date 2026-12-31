"""Hosted MCP only. All tool execution crosses the shared workspace service."""

import hashlib
import json
import re
import secrets
import time
from urllib.parse import parse_qs, urlencode, urlsplit
from uuid import UUID, uuid4

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse, HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt, csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from oauth2_provider.exceptions import OAuthToolkitError
from oauth2_provider.models import AccessToken, Application, Grant, RefreshToken
from oauth2_provider.oauth2_validators import OAuth2Validator
from oauth2_provider.views.base import RevokeTokenView, TokenView
from oauth2_provider.views.mixins import OAuthLibMixin

from .connections import Connection, PendingConsent
from .models import Membership
from .services import Limit, allowed_tools, audit, execute, member

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")
SCOPES = ("read", "write")
RESOURCE_METADATA = "/.well-known/oauth-protected-resource/mcp/"
TOKEN_AUTH = ("none", "client_secret_basic", "client_secret_post")


def resource():
    return settings.PUBLIC_ORIGIN + "/mcp/"


def checksum(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def current(membership):
    try:
        member(membership.user, membership.workspace_id)
    except (PermissionDenied, Limit):
        return False
    return membership.user.is_active


class WorkspaceValidator(OAuth2Validator):
    """Extend DOT at the grant boundary, inside the outer endpoint transaction."""

    def validate_code(self, client_id, code, client, request, *args, **kwargs):
        pending = PendingConsent.objects.select_for_update().filter(
            grant__code=code, grant__application=client,
        ).first()
        if not pending or not super().validate_code(client_id, code, client, request, *args, **kwargs):
            return False
        request.membership = pending.membership
        return request.user.pk == request.membership.user_id and current(request.membership)

    def validate_refresh_token(self, refresh_token, client, request, *args, **kwargs):
        family = RefreshToken.objects.filter(
            token_checksum=checksum(refresh_token), application=client,
        ).values_list("token_family", flat=True).first()
        connection = Connection.objects.select_for_update().filter(
            family=family, application=client,
        ).first()
        if not connection:
            return False
        if not super().validate_refresh_token(refresh_token, client, request, *args, **kwargs):
            if not RefreshToken.objects.filter(token_family=family, revoked=None).exists():
                disconnect(connection, "mcp.refresh_invalidated")
            return False
        return request.user.pk == connection.membership.user_id and current(connection.membership)

    def _create_refresh_token(self, request, refresh_token_code, access_token, previous_refresh_token):
        token = super()._create_refresh_token(
            request, refresh_token_code, access_token, previous_refresh_token,
        )
        if previous_refresh_token is None:
            Connection.objects.create(
                membership=request.membership, application=request.client,
                family=token.token_family, scope=access_token.scope,
            )
        else:
            Connection.objects.filter(family=token.token_family).update(scope=access_token.scope)
        return token

    def revoke_token(self, token, token_type_hint, request, *args, **kwargs):
        if request.client is None:
            return
        active = RefreshToken.objects.filter(application=request.client, revoked=None)
        digest = checksum(token)
        pair = active.filter(token_checksum=digest).first()
        if not pair:
            pair = active.filter(access_token__token_checksum=digest).first()
        if pair:
            connection = Connection.objects.select_for_update().filter(family=pair.token_family).first()
            if connection:
                disconnect(connection, "mcp.revoked")
        super().revoke_token(token, token_type_hint, request, *args, **kwargs)


def disconnect(connection, action):
    RefreshToken.revoke_family(connection.family)
    audit(connection.membership.workspace, connection.membership.user, action)
    connection.delete()


@require_GET
def metadata(request):
    issuer = settings.PUBLIC_ORIGIN
    return JsonResponse({
        "issuer": issuer, "authorization_endpoint": issuer + "/oauth/authorize/",
        "token_endpoint": issuer + "/oauth/token/", "revocation_endpoint": issuer + "/oauth/revoke/",
        "token_endpoint_auth_methods_supported": TOKEN_AUTH,
        "revocation_endpoint_auth_methods_supported": TOKEN_AUTH,
        "response_types_supported": ["code"], "code_challenge_methods_supported": ["S256"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "authorization_response_iss_parameter_supported": True, "scopes_supported": SCOPES,
    })


@require_GET
def protected(request):
    return JsonResponse({
        "resource": resource(), "authorization_servers": [settings.PUBLIC_ORIGIN],
        "bearer_methods_supported": ["header"], "scopes_supported": SCOPES,
        "resource_name": "Flowstack",
    })


def invalid(error="invalid_request"):
    return JsonResponse({"error": error}, status=400)


def singleton(params):
    return all(len(values) == 1 for _, values in params.lists())


def registered(params):
    app = Application.objects.filter(
        client_id=params.get("client_id"), registration_source="manual",
        authorization_grant_type=Application.GRANT_AUTHORIZATION_CODE,
    ).first()
    uri = params.get("redirect_uri", "")
    if app and uri.startswith("https://") and uri in app.redirect_uris.split():
        return app
    return None


@never_cache
@login_required
@csrf_protect
@require_http_methods(["GET", "POST"])
@transaction.atomic
def authorize(request):
    if request.build_absolute_uri("/").rstrip("/") != settings.PUBLIC_ORIGIN:
        return invalid()
    core = OAuthLibMixin()
    if request.method == "GET":
        params = request.GET
        if len(request.get_full_path()) > 8192 or not singleton(params) or params.get("response_type") != "code":
            return invalid()
        if params.get("resource") != resource():
            return invalid("invalid_target")
        if params.get("code_challenge_method") != "S256" or not re.fullmatch(
            r"[a-zA-Z0-9_-]{43}", params.get("code_challenge", ""),
        ):
            return invalid()
        app = registered(params)
        if not app:
            return invalid()
        try:
            scopes, _ = core.validate_authorization_request(request)
        except OAuthToolkitError:
            return invalid()
        if sorted(scopes) not in (["read"], ["read", "write"]):
            return invalid("invalid_scope")
        # Keep the validated request on the server. Never trust client-supplied
        # scopes, callback, account or challenge on consent submission.
        nonce = secrets.token_urlsafe()
        request.session["mcp_proposal"] = {
            "nonce": nonce, "when": time.time(), "user": request.user.pk, "app": app.pk,
            "scope": " ".join(scopes),
            "credentials": {k: params[k] for k in (
                "client_id", "redirect_uri", "response_type", "state",
                "code_challenge", "code_challenge_method",
            ) if k in params},
        }
        return render(request, "saas/consent.html", {
            "application": app, "write": "write" in scopes, "nonce": nonce, "resource": resource(),
            "memberships": Membership.objects.filter(user=request.user).select_related("workspace"),
        })

    proposal = request.session.pop("mcp_proposal", None)
    if (request.GET or not proposal or request.POST.get("nonce") != proposal["nonce"]
            or proposal["user"] != request.user.pk or time.time() - proposal["when"] > 600):
        return invalid()
    credentials = proposal["credentials"]
    app = registered(credentials)
    if not app or app.pk != proposal["app"]:
        return invalid()
    if request.POST.get("decision") != "allow":
        uri = credentials["redirect_uri"]
        error = {"error": "access_denied", "iss": settings.PUBLIC_ORIGIN}
        if "state" in credentials:
            error["state"] = credentials["state"]
        return HttpResponseRedirect(uri + ("&" if "?" in uri else "?") + urlencode(error))

    try:
        workspace_id = UUID(request.POST.get("workspace", ""))
    except ValueError:
        return invalid()
    selected = get_object_or_404(
        Membership.objects.filter(user=request.user),
        workspace_id=workspace_id,
    )
    try:
        workspace = member(request.user, selected.workspace_id, lock=True)
    except Limit:
        raise PermissionDenied
    credentials["resource"] = [resource()]
    try:
        uri, _, _, _ = core.create_authorization_response(
            request, proposal["scope"], credentials, allow=True,
        )
    except OAuthToolkitError:
        return invalid()
    codes = parse_qs(urlsplit(uri).query).get("code", [])
    if len(codes) != 1:
        transaction.set_rollback(True)
        return invalid()
    grant = Grant.objects.get(code=codes[0], application=app, user=request.user)
    PendingConsent.objects.create(grant=grant, membership=selected)
    audit(workspace, request.user, "mcp.consented")
    return HttpResponseRedirect(uri)


@csrf_exempt
@never_cache
@sensitive_post_parameters()
@require_POST
@transaction.atomic
def exchange(request, revoke=False):
    if (request.GET or request.content_type != "application/x-www-form-urlencoded"
            or not singleton(request.POST)):
        return invalid()
    if revoke:
        return RevokeTokenView.as_view()(request)
    if request.POST.get("resource") != resource():
        return invalid("invalid_target")
    grant = request.POST.get("grant_type")
    if grant not in ("authorization_code", "refresh_token"):
        return invalid("unsupported_grant_type")
    if grant == "authorization_code" and not re.fullmatch(
        r"[a-zA-Z0-9_~.-]{43,128}", request.POST.get("code_verifier", ""),
    ):
        return invalid("invalid_grant")
    if "scope" in request.POST and "read" not in request.POST["scope"].split():
        return invalid("invalid_scope")
    return TokenView.as_view()(request)


@never_cache
@login_required
@csrf_protect
@require_http_methods(["GET", "POST"])
@transaction.atomic
def connections(request):
    owned = Connection.objects.filter(membership__user=request.user)
    if request.method == "POST":
        identifier = request.POST.get("connection", "")
        if not re.fullmatch(r"[1-9][0-9]{0,17}", identifier):
            return invalid()
        item = get_object_or_404(owned.select_for_update(), pk=identifier)
        disconnect(item, "mcp.disconnected")
        return redirect("/connections/")
    return render(request, "saas/consent.html", {
        "connections": owned.select_related("membership__workspace", "application"),
        "resource": resource(),
    })


def challenge():
    response = JsonResponse({"error": "unauthorized"}, status=401)
    response["WWW-Authenticate"] = (
        f'Bearer resource_metadata="{settings.PUBLIC_ORIGIN}{RESOURCE_METADATA}", scope="read"'
    )
    return response


def rpc_error(code, message, identifier=None, status=200):
    return JsonResponse({
        "jsonrpc": "2.0", "id": identifier, "error": {"code": code, "message": message},
    }, status=status)


def parse_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate key")
    return obj


def invalid_number(value):
    raise ValueError("Invalid number")


@csrf_exempt
@never_cache
@require_POST
def mcp(request):
    if request.headers.get("Origin", settings.PUBLIC_ORIGIN) != settings.PUBLIC_ORIGIN:
        return HttpResponse(status=403)
    if request.GET:
        return invalid()
    bearer = request.headers.get("Authorization", "").split()
    if len(bearer) != 2 or bearer[0].lower() != "bearer":
        return challenge()
    tokens = AccessToken.objects.filter(
        token_checksum=checksum(bearer[1]), user__is_active=True, refresh_token__revoked=None,
    )
    token = tokens.select_related("user", "refresh_token").filter(
        refresh_token__isnull=False,
    ).first()
    if not token or not token.is_valid(["read"]) or token.resource != [resource()]:
        return challenge()
    live = Connection.objects.filter(
        family=token.refresh_token.token_family, membership__user=token.user,
        application_id=token.application_id, scope=token.scope,
    )
    connection = live.select_related("membership").first()
    if not connection or not current(connection.membership):
        return challenge()
    workspace_id = connection.membership.workspace_id

    def grant():
        # execute() calls this inside the same transaction as metering.
        locked = live.select_for_update().filter(pk=connection.pk).first()
        return bool(locked and tokens.filter(pk=token.pk, expires__gt=timezone.now()).exists())

    if request.content_type != "application/json":
        return HttpResponse(status=415)
    if request.headers.get("MCP-Protocol-Version", VERSIONS[0]) not in VERSIONS:
        return rpc_error(-32600, "Unsupported protocol version", status=400)
    if len(request.body) > 131072:
        return HttpResponse(status=413)
    try:
        body = json.loads(
            request.body.decode("utf-8"), object_pairs_hook=parse_object, parse_constant=invalid_number,
        )
        # Reject overflowed floats and lone surrogates before persistence.
        json.dumps(body, allow_nan=False, ensure_ascii=False).encode()
    except (ValueError, RecursionError):
        return rpc_error(-32700, "Parse error", status=400)
    if not isinstance(body, dict) or body.get("jsonrpc") != "2.0":
        return rpc_error(-32600, "Invalid request", status=400)
    identifier, method, params = body.get("id"), body.get("method"), body.get("params", {})
    if not isinstance(method, str) or not isinstance(params, dict):
        return rpc_error(-32600, "Invalid request", status=400)
    if "id" not in body and method.startswith("notifications/"):
        return HttpResponse(status=202)
    if type(identifier) not in (int, str):
        return rpc_error(-32600, "Invalid request", status=400)

    def result(data):
        return JsonResponse({"jsonrpc": "2.0", "id": identifier, "result": data})

    if method == "initialize":
        version = params.get("protocolVersion")
        return result({
            "protocolVersion": version if version in VERSIONS else VERSIONS[0],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "Flowstack", "version": "3.0"},
        })
    if method == "ping":
        return result({})
    if method not in ("tools/list", "tools/call"):
        return rpc_error(-32601, "Method not found", identifier)
    try:
        tools = allowed_tools(token.user, workspace_id, write=token.allow_scopes(["write"]))
        if method == "tools/list":
            return result({"tools": tools})
        name, arguments = params.get("name"), params.get("arguments", {})
        if not isinstance(arguments, dict) or not any(t["name"] == name for t in tools):
            return rpc_error(-32602, "Unknown tool or invalid arguments", identifier)
        retry = request.headers.get("Idempotency-Key", uuid4().hex)
        if not re.fullmatch(r"[!-~]{1,100}", retry):
            return rpc_error(-32602, "Invalid Idempotency-Key", identifier)
        key = "mcp-" + checksum(f"{connection.family}/{retry}")
        data = execute(token.user, workspace_id, name, arguments, key, surface="mcp", grant=grant)
    except PermissionDenied:
        return rpc_error(-32003, "Access denied", identifier)
    except Limit:
        return rpc_error(-32029, "Workspace plan or quota limit reached", identifier)
    except ValueError:
        return rpc_error(-32602, "Invalid tool arguments or retry key", identifier)
    return result({
        "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
        "structuredContent": data, "isError": False,
    })


urlpatterns = [
    path(".well-known/oauth-authorization-server", metadata),
    path(".well-known/oauth-protected-resource", protected),
    path(".well-known/oauth-protected-resource/mcp", protected),
    path(".well-known/oauth-protected-resource/mcp/", protected),
    path("oauth/authorize/", authorize),
    path("oauth/token/", exchange),
    path("oauth/revoke/", exchange, {"revoke": True}),
    path("connections/", connections),
    path("mcp/", mcp),
]
