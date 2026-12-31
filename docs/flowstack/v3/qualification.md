# Hosted service qualification

**2026-12-30 · HOLD.** The V3 candidate is an engineering build for controlled evaluation. No paying tenant, merchant approval, live campaign dataset, production callback, real notification, external deployment or commercial launch is established.

[Commercial journeys](acceptance.csv) · [Interactive English and Arabic board](dashboard/index.html) · [Original components](../../evidence/matrix/current.csv) · [Master Plan](../Master-Plan-V3.md) · [Provider gates](providers.md) · [Private staging](deployment.md)

## Reproduction

From an isolated checkout of the GitHub branch, install saas/requirements.txt and the two [client test packages](client.md). Use disposable inputs. The [customer workflow](../../../.github/workflows/saas.yml) installs Chromium for its optional device tests, initializes PostgreSQL and builds the image without deployment. The ordinary product test harness keeps mail in memory. Never enable the test settings on a reachable service.

```sh
python -B -m django makemigrations saas --check --dry-run --settings=saas.test_settings
FLOW_TEST_MCP_SDK=1 python -B -m django test saas --settings=saas.test_settings
python -B -m unittest deploy.test_stage
python -B -m unittest discover -s tests -p test_economics.py
python -B docs/flowstack/v3/dashboard/sync.py
python -B tools/check_public.py
```

The engineering run used the GitHub source archive, verified against its Git tree. Python loaded dependency wheels in memory and reconstructed Django template discovery and package paths. The host supplied UTC dates using Python's UTC timezone. The Windows SDK import used inert placeholders only for four unused Windows stdio dependencies. The official Streamable HTTP client code, actual allauth account model, OAuth Toolkit, views, migration graph and SQLite operations ran on an isolated in-memory database. The server bound only an ephemeral loopback port. This is separate from a clean image build and from PostgreSQL isolation evidence.

## Verified revision

[Source and tests](https://github.com/TheHalfmoon/Flowstack/tree/e6ebdf5f6524c0a8d96c595b9e822d8d2701f277). The Django suite reported 76 passes and three skips. The [hosted runner](../../../saas/qualification.py) now rejects skips, a missing mandatory method or a backend other than PostgreSQL. Its outcome checks were exercised separately with controlled inputs. The two PostgreSQL races and the Chromium layout check were skipped. A fresh SQLite memory database applied all 57 migrations and showed no model drift. The SDK exercised 73 V2 operations and the two hosted comparison tools successfully on synthetic evidence. The eight protected local operations were explicitly refused.

## Acceptance run

1. An English and an Arabic HTTP session each entered a domain, followed a real verification link from the test inbox, logged in and started a trial. Both received a dashboard in the expected reading direction. Separate cases reset a password, logged out, rejected unrelated access and required CSRF on public intake.
2. Both imported controlled evidence, exercised research and creative recommendations, downloaded cited comparisons, retried a request with one settlement, received test mail, invited a verified colleague and checked the owner's export boundary. Both reauthenticated to delete. The tests replaced the durable journal writer to prevent filesystem changes. They separately replayed deletion markers against two tenants. Full offline restoration on the target storage system is outstanding.
3. A separate live public run exercised the directory through the dashboard and recorded 14 daily article observations across English and Arabic. There were three lookup receipts, two comparison cards and one Arabic digest in the memory inbox. For December 28 to 29, English Apple Inc. moved from 3,332 to 3,548 views and Arabic Google from 438 to 426. These are article requests. Source links and reporting conditions are in the [provider review](providers.md). No new authorization for social analytics follows.
4. The official [SDK](client.md) negotiated version 2025-11-25 with a registered authorization code client. The controlled test selected a workspace, exchanged the PKCE code, read one scoped result, denied an unapproved write and returned HTTP 401 after revocation. The registered callback was inspected without contacting a third party. No Claude, Claude Code, ChatGPT, Codex or Cursor session was run.
5. The [Stripe and Paddle adapters](billing.md) exercised signed synthetic fixtures, duplicate and out-of-order events, capacity gates and checkout recovery. In each language [the extended journey](../../../saas/checkout_fixture.py) drove the official Stripe SDK against a replacement HTTP transport. A guest was refused checkout. An owner requested Pro, received its signed test event, received an invoice fixture, opened the portal route, requested annual Scale and returned to monthly Pro. The corresponding seat counts were 2, 3, 10 and 3. The period-end and final cancellation events preceded an export and database deletion. The owner-bound Paddle page rendered with a generated test token. Its initialization and help message branches ran with a JavaScript test double. There were no configured sandbox credentials in the execution environment. There was no payment, hosted portal visit or accepted provider event. Use [sandbox checks](sandbox.md) in an authorized test environment before making any claim about provider functionality.
6. Internal administration, cost recording and customer support have independent staff and service permission checks. The installation does not source production cost data. Slack output was captured through an explicitly injected test receiver only.

## Focused browser review

The first 390-pixel preview showed English signup labels on the Arabic page and reordered UTC timestamps. Explicit account templates, localized mail and isolated timestamps address these issues. The repeat browser review used read-only Django responses and controlled records. It checked English and Arabic signup and workspace pages side by side at 390 pixels, Arabic sign-in at desktop width and the language switch on this review board. The browser showed the translated labels, chronological UTC timestamps and two columns of usage counters. The HTTP tests separately check the confirmation message and link in both languages. Screenshots and test records were not persisted. The complete automated device matrix remains pending.

## Recovery exercise

Two workspaces with separate owners, sessions, content, pending deliveries and monitors were serialized in an SQLite memory snapshot. The test erased one workspace and its owner after that snapshot, recording both markers in memory. After restoring the earlier database, two reconciliation passes preserved the other owner's cited export, removed old sessions and suppressed dispatch. The [PostgreSQL rehearsal](../../../tools/verify_restore.py) uses separate disposable databases and a file journal on the GitHub runner. That rehearsal and target storage durability remain unverified.

## Independent product review

A fresh reviewer examined 16152a230ceec71543bcb23acf92150b2d79514e after the ten-persona [design review](egm/consolidated_review_report.md). The reviewer recommended HOLD. Findings are recorded against that snapshot.

|Issue|Engineering response|Open gate|
|---|---|---|
|Trial seats prevented an invitation before upgrading|Grant a second seat only during a current Starter trial. Retain one paid Starter seat. Protect existing data on downgrade and pause excess use.|Obtain product approval for pricing, run concurrent seat tests.|
|An abandoned checkout could block closure|Owner may reconcile the matching vendor checkout. Only provider-confirmed expiration or cancellation clears it.|Exercise both vendors' sandbox gateways and late callbacks.|
|Grace review and payment errors were inconsistent|Show read-only evidence while in grace, show configured offers by state and return localized error pages.|Verify real portal redirects and supported country.|
|Preference changes could double bill reports|Reserve one delivery per recipient, kind and period. Recheck generation before sending.|Test worker crashes, real queues and provider receipts.|
|Reports and assistant used different evidence|The monitor_changes operation, report and dashboard use the same comparison and evidence references. An owner can explicitly approve a cited set for client members.|Independently check licensed live examples with a named assistant.|
|Creative briefs showed raw dictionaries|Render an angle, evidence basis, alternatives and timed script with the raw result collapsed.|Review real customer inputs, accessibility and production layout.|

## Release decision

No phase below implies commercial qualification. Preserve the [original 83 outcomes](../../evidence/matrix/current.md), all 81 local operations and the independent V2 qualification gates.

|Stage|Recorded outcome|Remaining condition|
|---|---|---|
|00–04|Preservation, public comparison, EGM, copy-first screening and V3 plan|Revisit supplier and identity terms when choosing a jurisdiction.|
|05–07|Hosted schema, verification, sessions, roles, reservations and sandbox gateways|Google identity, MFA recovery, contention, merchant eligibility, tax, recurring invoices and enterprise agreements.|
|08–09|Public topic and peer acquisition, leased jobs, immutable daily pairs, explicit failure states|Commercial social posts, advertising, licensed redistribution, durable scheduling and measured coverage.|
|10–14|Bilingual dashboard, website, MCP, notification outbox and staff console|Real clients, tested deployment, staff operations, accessible browser trials, legal review and delivery integrations.|
|15–16|Pending Postral proposals and performance feedback fields, measured query comparison|No automated publication. Native switch requires hosted workload parity and real cost reduction.|
|17–18|Isolated container manifests, migration, browser and database test jobs, controlled journeys|Image smoke test, PostgreSQL races, external erasure journal durability, offsite backups and target restore. Hosted object storage remains disabled.|
|19–20|Independent findings and internal corrections|Fresh review after hosted results, signed-off customer journeys, release approval.|

Hold annual discounts while [modeled costs](economics/README.md) miss the full-use margin threshold. Do not launch, send customer mail, buy data or enable charging. A release requires a separate decision.
