# Flowstack V2 | Engineering decisions and execution
30 December 2026 • Owner: Astra • Working plan for the existing pilot

## Evidence boundary
This plan applies an engineering decision review to the supplied handoff. Reconcile the existing EGM report, pilot code and independent retest. No external certification is implied. Preserve V1, its scope and all unresolved requirements. Do not restart Deep REA. Use English for engineering work and support Arabic and English in the product.

Reported baseline pending reproduction: 43 chapters, 83 components and 83 evidence records, 21 candidate models, 24/25 synthetic positives found, 18 mapped MCP operations plus creative planning, 114 differential cases per platform and 14 application tests on Windows and WSL2. No claim of authenticated Volume equivalence. The previous source archive contains OpenCreative and research, not the pilot.

## Decision review
|Question|Decision for implementation|Alternative and reopening trigger|
|---|---|---|
|Pilot or new repository?|Extend a clean isolated copy of the working pilot. Preserve upstream snapshots and local modifications.|Replace a component only after a failing reproducible requirement.|
|Runtime|Keep Python as the executable reference. Benchmark C, C++ and Rust on the same input and hardware.|Adopt one native implementation per bottleneck after correctness and a meaningful measured benefit including transfer overhead. Retain fallback.|
|Storage|Preserve current persistence if adequate. Prefer SQLite for single-user installations. Store immutable observation times and stable IDs.|Evaluate PostgreSQL for measured concurrent write pressure or multi-user deployment.|
|Data access|Version the import contract and keep providers optional. No dependence on Volume services.|Enable live connectors individually after confirming permitted fields, usage, cost, freshness and failure handling.|
|Scoring|Separate ranking from binary spike detection. Expose sample size, missingness, baseline, timestamps and evidence.|Select models on development data only. Freeze the candidate before scoring an untouched time split.|
|Product delivery|Share domain operations across UI, CLI, API and MCP. Deliver a local release candidate first.|Remote multi-user deployment requires isolated workspaces, tested permissions and separate approval to deploy.|
|Postral|Use a draft export with versioned fields, source links and approval status. No automatic publishing.|Replace provisional mapping when the authoritative Postral contract is verified.|
|Arabic|Qualify interface, creative quality and speech separately.|Keep transcription optional with editable text and manual import if speech quality fails.|

## Release scope and dependency order
Checkpoint A is a local candidate, B is complete product qualification. Both remain in scope. Take the first runnable item. After FS00, run independent work concurrently only where workspace and resources permit. Preserve one integration owner.

|ID|Depends on|Implementation and evidence for completion|
|---|---|---|
|FS00|None|Find the authoritative pilot, capture revision or file manifest and preserve dirty files. Read EGM, pilot review and Master Plan. Map each of the three prior blockers to its fix and rerunnable test. Reproduce baseline with exact commands. Record a decision for each changed boundary.|
|FS01|FS00|Map 83 components to code, tests and missing behavior. Reconcile inherited requirements. Attach unresolved scopes to concrete tasks. Preserve license notices and verify donor revisions before reuse.|
|FS02|FS00|Import authorized post and ad snapshots. Validate platform, account, ID, published/observed time, URL, source and metrics. Reimport without duplicates, preserve later snapshots, quarantine invalid rows, test restore and workspace isolation.|
|FS03|FS02|Connect the bundled evaluator to actual pilot predictions. Reproduce synthetic findings with negatives included. Compare a simple baseline against the frozen candidate on eligible real held-out data. Report precision, recall, false alarms, missed IDs, support and excluded rows.|
|FS04|FS02|Implement media evidence from permitted files, scene timing, first three seconds, OCR and editable transcripts. Independently label Arabic, Saudi dialect, mixed and English clips. Report WER and CER per group, timing errors, hardware and memory. Preserve a manual path.|
|FS05|FS02|Build the four founder scenarios below against shared application operations. Support saved brands, watchlists, weekly reports, search, empty states and recovery.|
|FS06|FS05|Exercise API, CLI, UI and MCP with actual calls. Test all 18 mapped operations and creative planning, pagination where applicable, structured errors, persistence and explicit approval for side effects.|
|FS07|FS03, FS04, FS06|Build local candidate A. Test Windows install, offline launch, restart, export, restore, upgrade and uninstall on a clean profile. Label optional and experimental features explicitly.|
|FS08|FS02|Qualify each live data source separately. Test refresh, stale data, provider outage and deletion. Verify Postral draft handoff against its actual contract. Keep all missing providers visible in the matrix.|
|FS09|FS03|Measure end-to-end p50/p95, peak memory, cold start and ingestion on 1k, 10k, 100k records. Run 1M where feasible. Run differential tests including invalid and multilingual input. Record native adoption or rejection and rollback.|
|FS10|FS01, FS05|Complete remaining market search, brand identity, creators, comments, hooks, creative testing, ads, format discovery, historical comparisons, reporting and optional founder adapters. Each inherited requirement needs its own test and evidence record.|
|FS11|FS07–FS10|Test installed Windows, native macOS and Linux/self-hosted builds independently. Verify API/MCP clients, permissions, backup, restore, offline behavior and provider failure. Independent retest on exact build. Produce packages, dependency notices, evidence index, known limitations and GO/HOLD per target.|

## Founder acceptance
Run each scenario in Arabic and English through UI, API and MCP (24 runs minimum). Assert evidence IDs and factual agreement across surfaces. Separately test missing evidence, mixed scripts, stale data and insufficient history.
1. Diagnose the last three posts with age-matched baselines, uncertainty and one measurable experiment each.
2. Rank ten competitor posts by raw and relative performance. Show available coverage, shared patterns and counterexamples.
3. Produce five distinct, filmable weekly ideas with dated evidence, opening lines and shot plans. Mark unsupported ideas as hypotheses.
4. Rank Meta ads using known start dates or explicitly bounded observed durations. Do not infer profitability. Produce three distinct scripts with supporting references.

## Decision gates
Before integration, reproduce relevant prior corrections. Freeze only interfaces with passing contract tests. A missing external integration blocks its own acceptance. Continue independent work. Before unlocking a held-out dataset, document acceptable error costs, pass thresholds and minimum support by cohort. A missing target or inadequate sample yields INCONCLUSIVE. Synthetic results never qualify live accuracy. Keep recognition claims separate from Arabic UI readiness. WSL2 does not qualify native macOS.

Track requirement, owner, dependency, revision, command, environment, evidence path, result and next action. Never count document creation or tool registration as a tested capability. Keep a continuation record after each wave. Only reviewed source and sanitized evidence may be published in the canonical repository. No service deployment, paid resources or publishing on social accounts.
