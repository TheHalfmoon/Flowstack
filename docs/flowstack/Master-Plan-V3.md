# Flowstack Master Plan V3

**Hosted SaaS is primary. Release HOLD.** Author — Flowstack Engineering. [Decision inputs](v3/commercial-delta.md) · [Review and resolutions](v3/egm/consolidated_review_report.md) · [Source inventory](v3/sources.md). The original [V1](Master-Plan-V1.md) and [V2](Master-Plan-V2.md) implementations, evidence and 81-tool local boundary stay available. No migration of an operator profile is implicit.

## Product contract

An English or Arabic visitor can inspect a dated example, enter a business domain as text, verify email and create a trial workspace. A domain is disclosed to an approved directory only on an explicit search. Empty or stale coverage is visible. The minimum useful result is a change between two dated observations with both references, the limits of that comparison and one testable idea tied to a specific opening hook. For video use a timed excerpt, for text a cited span. If support is missing, show the gap. An unchanged message and a failed scan must never become new-campaign alerts. The report and a real assistant client must return the same evidence.

A founder needs the actual cost at the quota limit before enabling a source. Each supplier needs independent authorization for display, derived metrics, storage, geography, redistribution, freshness and erasure. Wikimedia article attention and Wikidata company matches are auxiliary coverage. They cannot pass the social or advertising gate. For launch require one authorized current social post and one ad from each promised network with a successful acquisition in the last 24 hours, original dates, cost attribution and rights. Record gaps when a provider is late. Compare false alerts and misses on an unseen chronological cohort. No implied platform authorization.

The visitor pages, source-limited public research, authentication, language setting, protocol metadata and validated supplier callbacks are explicit exceptions to workspace membership. They cannot read private profiles by default. Support intake has no anonymous read route. Every private resource uses an authorized parent, including work scheduled on another process. Administration requires separate staff authorization. Never accept a customer assertion of a staff role, workspace grant or payment.

## Boundaries and authority

One PostgreSQL database supports an application and a scheduled worker. Django sessions and django-allauth manage identity, verified email, optional Google sign-in, recovery, devices and multi-factor authentication. Use Django OAuth Toolkit with a registered client, authorization code, PKCE S256, one resource audience and explicit consent for one workspace. Limit remotely exposed tools by scope, role, plan and hosted availability. Recheck current user and grant on every call. Removal of a member invalidates their grants and pending work. Require reauthorization after revocation.

Each workspace UUID belongs to an organization. Personal, team, agency and client are labels on the same schema. The designated owner foreign key is mandatory. Unique membership by workspace and user. Lock affected workspace and membership rows in a consistent order. An active member may take ownership only through a confirmed transfer by the current owner. Demote the previous owner in the same transaction. Invite one verified address, expire after seven days and count reserved seats until expiry or revocation. Enforce capacity again on single-use acceptance. A suspended identity has no active authority.

|Role|Maximum authority within the selected workspace|
|---|---|
|Owner|Transfer, billing, membership, access, export and erasure|
|Administrator|Operational administration and management of lower roles, no transfer, billing or erasure|
|Manager|Manage monitoring, team reports and shared editorial records|
|Analyst|Research, evidence review, controlled analytics and permitted report generation|
|Editor|Read research and change shared creative work|
|Viewer|Read non-sensitive shared results|
|Client|Only explicitly approved report output, never the underlying private workspace|

The workspace is the billing unit. Limit free trials to one per verified account and one initial workspace, three days without a card and no automatic renewal. Additional paid workspaces require an authorized subscription or a separately issued agreement. Monthly test tiers cost USD 29, 89 or 199, with up to 5, 20 or 60 watches, 250, 1,000 or 3,000 monthly live lookups and 1, 3 or 10 seats respectively. The product review added one temporary guest seat on the three-day Starter trial so that invitation can precede payment. Paid Starter retains one seat. An over-cap workspace pauses research until capacity is restored without deleting evidence. Annual and enterprise terms are conditional. Model annual at ten monthly units for sensitivity only. No final pricing is approved. Default supplier spending cap is zero. Never spread a workspace allowance across independent tenants. Inspect all five modeled scales including full utilization before enabling checkout.

Count daily research and breakdowns by UTC day. Count lookups, reports, exports, API and MCP calls by UTC calendar month. Seats, storage and targets are current gauges. Zero means unavailable. Centralize the catalog and check in web, API, connected desktop, worker and MCP. A new request binds a unique workspace request key to actor, surface, payload digest and operation. Under a short lock check fresh permissions, deduplicate and reserve capacity. Execute any network or prolonged computation outside the lock. Recheck actor, grant version and resource state before committing. Settle once, release known failures and quarantine ambiguous external outcomes. Expire abandoned reservations after a finite lease. Refuse stale or mismatched keys. No billable action that lacks these controls may be enabled.

## Payment, data and recovery decisions

Use provider interfaces. Initial reference is a test-mode Stripe SDK integration, with alternative provider evaluation independent of incorporation. Never infer eligibility or residence from a bank, location or language. Never accept a live credential or live event. Only verified provider state changes access. Reject a forged event or mismatched workspace and customer. Deduplicate provider event ID and reconcile against the latest subscription, including old events. A redirect never pays an invoice.

|State|Customer access|
|---|---|
|Trial|Capped service strictly before cutoff, no invoice on expiry|
|Active or canceling|Service through verified paid period. Canceling prevents renewal. Reactivation requires provider confirmation.|
|Past due|Existing workspace review during at most three days of grace, no new spending or scheduled work|
|Expired, canceled or unpaid|No paid operations. Keep owner billing, cancellation, subject rights and erasure available.|
|Suspended|Deny product access and route rights requests to verified support.|

Monitor only fixed providers and explicit targets. Separate snapshot facts from scan attempts. Unique key per workspace, provider, target, source item and observation. A failed attempt records a gap, keeps permitted history, honors Retry-After and does not advance the last successful fetch. Work has a unique due slot, finite lease and a binding to the current approval generation. Regrant creates a new generation. At delivery recheck that generation, authorization, source rights and recipient preferences. Use a unique delivery key per tenant, report, channel, recipient and period. Uncertain outcomes require reconciliation. Pause new targets if oldest due work exceeds two intervals or retained evidence reaches the configured limit. Escalate through the console. Scale the existing worker before introducing another queue.

When evidence rights expire, suppress dependent detail, reports, responses and caches. Do not retain deleted private body text in audit. Separate account portability from an owner workspace export. Exclude credentials, other members' notes, private support correspondence and other tenants. Require ownership transfer or removal of owned workspaces before account deletion. Cancel pending work and invalidate client grants. Never silently orphan a live subscription. Record opaque erasure markers independently of the backup being restored. Recovery remains offline until a trusted current deletion log is reconciled against restored database, storage and queues. Test that an erased subject and workspace stay absent, a control tenant survives and jobs do not resume unexpectedly. External provider, legal retention and backup procedures require independent qualification.

## Storage and test contracts

The owner column is authoritative. Other permissions use a unique workspace and user pair. Bind OAuth consent and pending work to the actual membership, including its lifetime. A workspace has one subscription account. Deduplicate callbacks by provider and event ID. Persist immutable normalized evidence indexed uniquely by (workspace, reference) and (workspace, item, UTC observation). Reject conflicting facts or payloads. Assign monotonically increasing ingestion revisions under the tenant lock. Filter by workspace, revision, timestamp and rights before building the archive and the latest projection with ledger.project. Store acquisition time, expiry and attempt outcome separately from V2 facts. A successful empty result means zero matches within declared coverage. Show failed, stale and unavailable states separately and disable unavailable actions.

Allow only named canonical research operations and their matching aliases after schema and action checks. Reject customer changes to plan capacity, local devices, synthetic delivery and archive maintenance. Limit writes to explicit roles with a write grant. A retry may return a compact settlement reference without retaining raw customer data. At most one in-flight attempt per key. Expire unfinished reads after five minutes. In order Starter, Pro, Scale use daily research 100/500/1500, monthly API 500/3000/12000, MCP 250/1500/5000, reports 31/124/372 and exports 5/20/60. Retain 30/90/180 days subject to shorter supplier terms. AI, media and premium suppliers start disabled. Price and cost scenarios cover [10 through 100,000 accounts](v3/economics/README.md) at partial and full usage.

## Detailed Implementation Plan

|Order|Implementation and completion evidence|
|---|---|
|V3-00–04|Preserve f8142cdc, all 43 chapters, 83 checks and the existing PR stack. Publish the delta, ten isolated reviews, source screening and this decision record.|
|V3-05–07|Add saas/settings.py, models.py, migrations/, services.py, billing.py and urls.py. Exercise verified identity, simultaneous invitations, transfer, isolation, last-unit races, cancellation and duplicate settlement. No sandbox success until accepted by a provider.|
|V3-08–09|Add saas/providers.py and jobs.py. Test live approved sources separately from fixtures. Test withdrawal during work, two consumers and stale delivery.|
|V3-10–14|Add saas/views.py, templates/, public routes, notifications, restricted operations, OAuth consent and MCP. Test both languages at phone and desktop widths, keyboard navigation, access expiry, revocation and named clients.|
|V3-15–16|Retain Postral pending draft envelope. Transfer requires separate approval. Measure recurring compute by request on the same hosted machine. Preserve native C, C++ and Rust parity tests. No cost saving claimed from isolated throughput.|
|V3-17–20|Add deployment configuration and a hosted qualification workflow. Run migrations on an isolated empty database, record schema and test snapshots before upgrade, run Django and V2 suites and automated journey tests, then independently audit the deployed staging build. Restore into an isolated database for rollback. Reconcile the external erasure ledger before restoring traffic. Never auto-deploy, enable paid capacity or promote releases.|

For staging use python -m django migrate --settings=saas.settings and python -m django check --deploy --settings=saas.settings. Run the commercial tests with the dedicated test settings, followed by python -B -m unittest discover -s tests -v and tools/check_public.py. These must pass with no cross-tenant rows, duplicate usage or external effects. A rollback to f8142cdc keeps the hosted service disabled and leaves all original desktop data untouched. Reversing a destructive database migration is not a recovery plan.

## Commercial decision

An internal design can authorize independent implementation while launch is blocked. Preserve every unproved behavior in the commercial matrix. Require a named supported assistant performing an authorized read and receiving a denial after revocation, official test checkout and cancellation, controlled test delivery, real licensed social and advertising coverage, verified data rights, billing eligibility, independent reviews and a separately approved launch. Costs must support full quotas or require lower limits and a new pricing decision. Local validation, simulated state and hosted qualification are separate conclusions.


## Change inventory and rollback

Create under saas/ the settings, test_settings, wsgi, models, migrations/0001_initial, services, urls, commerce, billing, providers, jobs, management command, public, views, connections, remote, oauth_config, templates, static, test modules and requirements. Add deployment files, a dedicated Actions workflow, tools/economics.py and tests/test_economics.py. Modify AGENTS.md, STATUS.md, CONTINUATION.md and ROADMAP.md. No deletion of V2 paths. Preserve the [source decisions](v3/sources.md) for optional draft handoff to Postral and keep its publication boundary closed. Compare the V2 native output to the Python reference on identical inputs before enabling a native path.

For each additive stage run python -m django test saas --settings=saas.test_settings and check migrations with python -m django makemigrations --check --dry-run --settings=saas.test_settings. Specifically exercise identical observation keys across tenants, stale authority, role downgrade, expiry, unavailable sources, regrant after cancellation, tool alias controls and isolation under replay. Revert the affected branch commit before publishing a failed stage. After database writes freeze workers and ingress, reconcile settlement and erasure logs and restore only through the offline recovery procedure.
