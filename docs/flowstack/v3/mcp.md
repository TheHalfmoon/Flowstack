# Connecting an assistant to Flowstack

This is the hosted integration contract. Production activation and client qualification are pending. The localhost dispatcher and its 81 operations remain separate. No files, profiles or local methods become available through this endpoint.

## Operator setup

Configure a canonical HTTPS origin in PUBLIC_ORIGIN without a trailing slash. Route the exact paths below through the same origin and preserve HTTPS at the application boundary. Disable logging of query strings, authorization headers, cookies and form bodies. Rate limit authorization, exchange and MCP traffic at ingress. Enforce a 128 KiB MCP body limit there as well. Run the OAuth Toolkit cleartokens command on a schedule. Use PostgreSQL in shared environments to enforce row locks.

Use an administrator account to register a separate Django OAuth Toolkit application for each reviewed integration. Obtain the exact HTTPS callback from the client administrator. Configure authorization code, the matching public or confidential client type, an identifiable name and that exact callback. Leave skip authorization disabled. Provision the client ID and any confidential-client secret privately. There is no public registration endpoint. Loopback-only clients, custom callback schemes and clients that require dynamic registration are currently unqualified.

This integration uses the [Django OAuth Toolkit 3.4.2 distribution](https://pypi.org/project/django-oauth-toolkit/3.4.2/) under BSD-2-Clause. Its OAuthLib backend handles grant validation, PKCE, token rotation and storage. Retain upstream notices and license texts when distributing dependencies. Flowstack adds the workspace consent binding, audit integration and the restricted hosted tool surface.

## Customer setup

1. Obtain the registered client configuration. Set the Streamable HTTP URL to `https://<host>/mcp/`, preserving the trailing slash. Never paste an access token into a chat.
2. Start OAuth sign-in. Check the app name, client ID, destination and permissions before choosing one workspace and selecting Allow. Start with `read`. Only request `read write` for workflows that need to change workspace data. Workspace roles and subscriptions still apply.
3. List tools and run `research` with an empty arguments object. Check the workspace usage history. Open `/connections/` to revoke access. Removing a membership also ends access.
4. To change the target workspace, disconnect and authorize again.

|Client|Connection path and qualification requirement|
|---|---|
|Claude|Use a custom remote connector with the assigned client configuration. Confirm that the account and tenant settings allow custom connectors.|
|Claude Code|Configure an HTTP MCP server and authenticate from the MCP menu. Verify callback and client registration support in that release.|
|ChatGPT|Where available, add a custom app in developer mode. Confirm the workspace permits it and the client supports the registered OAuth configuration.|
|Codex|Configure a remote MCP server URL and run the client’s MCP login flow. Verify callback compatibility first.|
|Cursor|Add a remote server under MCP settings and use its OAuth connection flow if the assigned registration is supported.|
|Other clients|Require Streamable HTTP JSON responses, RFC 8707 resource indicators and a pre-registered client.|

Successful connections remain unverified. Stop if the client cannot use the assigned registration, callback or resource indicator. Never substitute a shared token.

## Wire contract

- Discovery uses `/.well-known/oauth-protected-resource/mcp/` and `/.well-known/oauth-authorization-server`. Unauthenticated POST requests receive a Bearer challenge.
- Request `/oauth/authorize/` with response type code, a state value, exact callback and S256 challenge. Include the full endpoint as `resource` at authorization, token exchange and refresh. Verify state and issuer on return. POST URL-encoded requests to `/oauth/token/` and `/oauth/revoke/`. Access expires after 30 minutes. Store each rotated refresh token safely. Reuse invalidates the family.
- POST one JSON-RPC message to `/mcp/` with a bearer header. Send `initialize`, then `notifications/initialized`, then `tools/list` or `tools/call`. Supported protocol dates are 2025-11-25, 2025-06-18 and 2025-03-26. The server is stateless. GET returns 405. No SSE or browser cross-origin access is advertised.
- Send a distinct `Idempotency-Key` header per logical tool call and reuse it on retries. Without this header every call is treated as new. JSON-RPC IDs are client-local and can repeat across launches.
- HTTP 401 requires valid authorization. HTTP 403 blocks a disallowed browser origin. JSON-RPC -32602 indicates invalid arguments or an unavailable tool, -32003 indicates denied access and -32029 indicates a plan or quota limit.

## Verification

Run the Django test suite for `saas.test_remote` under the integration test settings. Then use a controlled HTTPS host, two users and two unrelated workspaces. For each supported client record its version, actual callback type, consent in English and Arabic, read and write scope behavior, retry metering, denied access, rotation, revocation and redacted usage evidence. Verify isolation under simultaneous calls and revocation on PostgreSQL. Django request tests alone do not establish hosted interoperability.
