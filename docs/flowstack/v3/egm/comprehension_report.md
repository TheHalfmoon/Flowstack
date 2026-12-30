## What this proposes

Flowstack would add an English and Arabic web service where visitors can inspect dated competitor evidence and verified users can start a capped trial. A shared Django service would enforce workspace permissions, consent, quotas and billing across customer requests and scheduled work. This phase would test the customer journey in staging and leave production activation to a separate decision.

## How the existing system works, per this document

V2 runs on an operator’s device, where a local process manages one SQLite profile and its permissions. Its catalog contains 81 operations, some of which depend on local files or devices. Local access cannot establish a hosted customer’s identity or entitlements.

- **R1 Major** — `docs/flowstack/v3/review-target.md` (lines 8–14 and 23, Overview and goals, Technical plan and step 2). Anonymous visitors can explore public evidence, yet every request must bind to a principal and tenant. Explain how public requests meet that rule or which routes are exempt.
- **R2 Major** — `docs/flowstack/v3/review-target.md` (lines 10, 14 and 26, release requirements and step 5). “Client connection” could mean a client workspace, desktop connection or MCP assistant. Identify which connection must pass the release test and what demonstrates success.
- **R3 Nit** — `docs/flowstack/v3/review-target.md` (lines 19–22, Alternatives and step 1). “Postral,” “approved draft exchange,” “native differential suite” and “current stack” lack definitions or references. A newcomer cannot identify the integration boundary, required tests or branch starting point.

Both requested files were read in full.
