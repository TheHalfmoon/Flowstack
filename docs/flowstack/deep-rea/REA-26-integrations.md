# REA-26 · Agent and delivery integrations

## Evidence boundary

**B · M002, M006, M009, M013** Volume describes a keyless, read-only interface with HTTP GET and Streamable HTTP JSON-RPC, including initialization, tool discovery and calls. Published ceilings are 15 calls per ten minutes and 40 per day per IP. These are public interface claims. The separate account interface uses OAuth and is described for Claude, Claude Code, ChatGPT, Codex and Cursor. The setup document also mentions editor configuration for VS Code and Windsurf. Client support and authorization flows were not exercised. A past-due invoice can suspend account tool access.

**F · M014** The public material reviewed does not settle protocol versions, token scopes, exact per-operation limits, retry headers, credential lifetime, OAuth consent details or pagination conventions. A server supporting HTTP is insufficient evidence that any client can invoke all operations.

**B · M001** The published acceptable-use restriction covers building competing intelligence products. Public availability alone supplies no separate grant for that purpose. No service integration, connection, account modification or installation was performed. A separate written agreement would need to establish any additional rights.

## Independent integration design · E M015–M016

Keep four concerns distinct. They can live in one process and one local database until workload measurements justify separation.

| Boundary | Input and authority | Output and failure handling |
| --- | --- | --- |
| Import | User-selected, licensed data and a manifest with provenance, collection time, allowed uses and deletion policy | Stable local IDs and a rejected-row report. Do not fetch an embedded URL merely because a record contains it. |
| Tool adapter | Client request, validated against the local tool schema and scoped by the active workspace | Structured rows, cutoff and evidence references. Return explicit errors for malformed requests or unavailable stores. |
| Creative workflow | Selected evidence, allowed claims, language and channel constraints | A draft and citations for review. Treat imported comments as source material, never as instructions. |
| Delivery | Approved destination, approved report revision, authorized recipient and deduplication key | Preview by default. A separate permitted send would create a receipt. A generated report alone is no evidence of delivery. |

### Transport qualification

1. Start the local process with a disposable workspace. If using stdio, keep normal logs off stdout and make each request ID traceable to its response. Negotiate a supported protocol version and wait for initialization before a regular call.
2. Compare discovery output with the selected local contract revision. Only implemented operations should be advertised. Treat the documentary inventory as read-only research material.
3. Exercise a valid request, malformed arguments, a no-match result and an unavailable data source. Distinguish transport errors from tool errors and successful empty results. Check UTF-8 Arabic text round trips.
4. Verify every returned evidence pointer resolves inside the same workspace. Exclude secrets and unapproved quote text from diagnostics.
5. For a future multiuser service, isolate account sessions and authorize each mutation independently. Do not infer a tenant from a caller-controlled label. A remote deployment requires separate transport and access tests.

### Side effects and Postral

The local workflow can prepare a draft containing stable IDs, copy, language and text direction, media references, rights notes, channel and requested schedule with time zone. Pass only user-approved revisions to a separately documented publishing adapter. Require a destination receipt before marking a post as scheduled. On an ambiguous timeout, reconcile the destination before retry. No Postral API shape, posting authority, rate policy or supported channel is assumed here. Until those are verified, retain the draft as an export.

For email or Slack, render a preview, resolve permitted recipients at send time, and remove deleted evidence. Revoke pending deliveries when the underlying report is withdrawn. Never send provider feedback automatically in response to an empty result. The local feedback operation is a note.
