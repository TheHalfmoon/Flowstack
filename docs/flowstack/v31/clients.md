# Hosted MCP client qualification

## Counting operations

Each registered name counts once, including 18 compatibility aliases. Resolve each alias before applying the read and write policy. The [complete inventory](clients.csv) gives every registered name, its canonical operation and the minimum grant for an eligible member.

| Source | Read | Read and write | Refused | Names |
| --- | ---: | ---: | ---: | ---: |
| Local registry | 59 | 14 | 8 | 81 |
| Hosted additions | 2 | 0 | 0 | 2 |
| Hosted successes expected for a fully entitled owner | 61 | 14 | 0 | 75 |

The two additions are `monitor_changes` and `export_comparisons`. Both require research access. Exports consume an additional quota. A Postral draft remains pending approval.

| Intentionally local operations | Reason to exclude them from the shared service |
| --- | --- |
| `analyze_video` | Local media analysis assumes local assets. |
| `watch_limit` | Customers cannot change their hosted plan allowance with a tool call. |
| `simulate_delivery`, `review_delivery` | These operate on a local delivery simulation. |
| `public_lookup` | The local synthetic resolver cannot establish live coverage. |
| `archive_month`, `report_editions` | Local report storage has no hosted contract here. |
| `watch_alerts` | Local alerts are separate from consented workspace notifications. |

## Reproduce the checks

Use the dependencies installed by the hosted qualification workflow. Run the Python SDK suite with PostgreSQL. Its two cases check a restricted grant and the complete owner catalog, including eight explicit refusals and 75 settled operations.

```bash
FLOW_TEST_MCP_SDK=1 python -m django test saas.test_client_sdk --settings=saas.test_settings -v 2
```

For the separate named-client check, run this step on an ephemeral GitHub-hosted Ubuntu 24.04 x64 runner after setting up Python 3.13, the application requirements and httpx 0.28.1. Allow five minutes. Use a clean checkout without persisted credentials.

```bash
bash tools/verify_codex.sh
```

The helper verifies the [official native package](https://registry.npmjs.org/@openai%2fcodex/0.180.0-linux-x64) against its pinned SHA-512 digest, then creates a Linux network namespace with only loopback. It drops privileges and clears the environment before running Django against an in-memory SQLite database. The helper deletes its temporary files on exit. No model turn, personal configuration, saved credentials or public listener is needed.

The Django test signs a verified fixture user into a consent form with two workspaces, chooses one, and exchanges a registered public client's S256 authorization code. A temporary process passes only the resulting read grant to Codex through its [bearer configuration](https://developers.openai.com/codex/mcp/). This exercises Flowstack consent and Codex's actual Streamable HTTP client separately. Native Codex browser login and client registration remain untested.

The [app-server protocol](https://developers.openai.com/codex/app-server/) starts an ephemeral thread. The [status request](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/app-server-protocol/schema/typescript/v2/ListMcpServerStatusParams.ts) must return 61 read tools, omitting write and local operations. A [direct tool call](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/app-server-protocol/schema/typescript/v2/McpServerToolCallParams.ts) must return evidence from the chosen workspace only. Subsequent calls check a past-due workspace during grace (RPC error `-32029`), restored research access, then HTTP 401 after revocation. The server records method, status and RPC code in test memory to distinguish denials from client-side errors. Only two successful calls may settle.

## Recorded named-client run

[Codex 0.180.0 on Ubuntu 24.04 x64](https://github.com/TheHalfmoon/Flowstack/actions/runs/52867401576/job/163664010878) passed the live HTTP test once with no skipped checks at 7351d74f88e981fcb6a1312bf5a092246dd2a238. The CLI warned that temporary PATH aliases were unavailable. The app-server process still ran, enumerated 61 read tools and settled two successful research calls against the selected workspace. An intervening entitlement failure returned -32029 and a post-revocation call returned 401. The test driver performed consent and token exchange. The client used that test bearer in an isolated namespace. This demonstrates client transport and server enforcement. Interactive account linking and a public HTTPS service remain untested.

The [separate SDK job](https://github.com/TheHalfmoon/Flowstack/actions/runs/52867401576/job/163664010327) exercised both scopes over HTTP with PostgreSQL. Eight deliberate refusals remain.

## Evidence boundary

Registry reconciliation passed against `956454e`. The driver passed a synthetic stdio parsing check and its TOML and shell syntax were checked. These checks do not establish client compatibility. Count Codex 0.180.0 as exercised only when `CodexTest.test_codex_streamable_http` passes without a skip on the exact revision under review. Preserve its job URL, revision, runner, version and outcome. A skipped test, a protocol schema review or a Python SDK result alone cannot qualify a named client.

Claude Code, Cursor and ChatGPT have no recorded named-client run in this check. Their native authorization flows, registration requirements, managed policies and connection to a public HTTPS service remain open. Never paste a personal token into the fixture or reuse its loopback address for a hosted connector.
