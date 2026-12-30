# Flowstack Master Plan V2

Engineering decision record · 30 December 2026 · Astra owns integration and rollback

## Authority and scope

[The engineering work orders](v2/input/Plan.md) extend [V1](Master-Plan-V1.md) and [Deep REA](deep-rea/REA-00-Executive-findings.md). Preserve every inherited component, even if its local implementation or original behavior remains unknown. The governing release record is the evidence matrix for the actual build.

The verified V1 pilot and its [sanitized manifest](v2/BASELINE.sha256) anchor rollback. The public baseline is recorded in the repository history. V2 operates on a separate database. Copy the V1 store while closed, test the copy and retain the original for downgrade. Reverting means reopening the original under V1. V2-only history remains in its own file.

The [independent audit](v2/baseline-audit.md), [component register](v2/coverage.csv) and [mapping corrections](v2/coverage.md) supersede optimistic equivalences. Three local core actions, 42 partial and 38 absent describe the starting point. Preserve the 43 chapters, 21 models, [source registry](deep-rea/VOLUME_SOURCE_REGISTRY.csv), [tool mapping](deep-rea/MCP_PARITY_MATRIX.csv) and [actual local contracts](deep-rea/mcp-contracts.json). All 15 vendored files matched the [hash register](deep-rea/opencreative-files.csv) for MIT OpenCreative 651aa480c751cf9e58d8ada0b46e4fae1a3a450e. Retain its license, design principles and local reference. No additional service rights follow.

## Confirmed V1 corrections and remaining risks

|Risk and evidence|Control and retest|
|---|---|
|P1. Replacing the collection could lose writes. The corrected code rejected row 33 in a daily cohort and admitted one of two writers at 32.|Keep V1 validation. Validate original UTF-8 bytes and reject duplicate object keys. Bind the preview receipt to those bytes, format, workspace and revision. Reject stale commits. Exercise contention, interrupted commit, restore in a fresh workspace and isolation.|
|Backup returned the newer collection while the tab displayed the prior one. Agent metadata reported 3 with tools at 2.|Use one SQLite read transaction per versioned result. Compare collection and revision, require refresh on drift and reconnect stale sessions. Test exports and metadata after an external change.|
|P2. Publication-day medians addressed ordering. Four leaders and 11.0811× at the top reproduced. A half-view threshold still rounded up.|Use exact integer or rational intermediates. Display rounded values only. Test threshold ± a half view, ties, missing history, recency and an eligible day beyond 5,000.|
|P3. The original 18 calls and four-brief sprint passed via stdio. Calls before initialization and 121-character brand selection exposed gaps.|Enforce protocol lifecycle, one 128-character brand boundary, read-only default for agent sessions and explicit operator authority for changes. Test a real subprocess, both languages, pagination, errors and persistence.|
|Timestamps outside the clip could disappear.|Reject invalid manual intervals. Preserve originals and corrections. Check shot boundaries, absent models and quality by language.|
|Providers may withdraw data. Profiles can contain sensitive text.|One local operator per OS profile. No third-party execution, telemetry or background upload. Remove withdrawn data and exclude revoked cache entries on restore. Keep connectors requiring unverified retention guarantees disabled. The operator must also retire independent exports.|
|Native transfer overhead or nonportable builds outweigh kernel gains.|Retain Python. Compare all three kernels and whole jobs. Demand exact results, stable p95 improvement of at least 20% on repeated target workloads, no material memory regression and a tested fallback before adoption.|

[Prior review](egm/consolidated_review_report.md) · [corrections](Implementation-addendum.md) · [pilot decision](deep-rea/pilot-review.md) · [V2 review](v2/egm/consolidated_review_report.md) · [Windows measurements](v2/verify/delta.json) · [Ubuntu measurements](v2/linux.json)

Run from the baseline checkout with Python 3.14 on Windows or python3 on WSL2 Ubuntu. Both passed 14 tests and 114 differential inputs for each native library. The silent clip timing is a different workload from REA-32. Full-job superiority is unresolved.

```
python -B -m unittest discover -s tests -v
python -B tests/evaluate.py scratch/repeat.json
node docs/flowstack/deep-rea/check-concept.cjs
python -B native/bench.py scratch/win scratch/windows-rerun.json
python -B tests/browser_smoke.py
python -B tests/dashboard_smoke.py
bash -lc 'python3 -B -m unittest discover -s tests && python3 -B native/bench.py scratch/ubuntu scratch/linux.json'
```

## Revised implementation contract

Set FLOWSTACK_CHROMIUM to an installed Edge or Chromium executable for the browser checks. Keep the [five stages](v2/egm/preflight.md) as a frozen review trail. The following decisions supersede ambiguities in the review draft.

**FS00–02.** The desk row owns identity, monotonically increasing revision, preferences and the mode. In legacy mode it contains only V1 rows. In history mode only the observations table supplies evidence. Start new user profiles empty. Explicit demo mode replaces a collection with clearly marked fictional examples. A first history import cannot append to populated legacy data. Never infer observation times from a V1 publication date. Keep V1 as an explicitly labelled legacy analysis. Avoid a dual write. Reopen PostgreSQL only for concurrent users or measured unacceptable contention.

Use UTF-8 JSON with schema flowstack/2 and observations, or headered CSV. Each row carries platform, account, id, brand, kind, hook, topic, format, published_at, observed_at, views, source and url. Allow null publication and views for ad sightings. Use UTC-normalized timestamps, plain HTTPS links and integer nonnegative counts within the exact browser range. Preserve raw id. Derive stable item keys from platform/account/id and distinct citation keys including observation time. Repeating identical facts is a no-op. Reject conflicting facts and report row positions and reasons. Invalid envelopes abort. Display the summary before an explicitly approved transaction. Backup includes preferences, observations and their first accepted sequence. Replay a selected sequence before a late import. A replacement or restore rotates identity. An external backup is an operator-managed snapshot.

**FS03–04.** Follow the [freeze](v2/evaluation-freeze.md). All history-backed surfaces use the same scorer. Select earliest event per item per elapsed day, compare as of its timestamp against first observations in the same bucket, only earlier UTC publication days, and never later knowledge. Show the latest available measurement with the bucket and baseline evidence. Unsupported results abstain. Use full history before interactive limits. V1 separately uses exact publication-day medians. Keep deterministic ID ties. Media corrections preserve original timed text and file identity. Require observation links before admitting shot citations. Manual text remains available offline. Independent reference transcripts and timing errors are required separately for English, Arabic, Saudi and mixed speech.

**FS05–06.** Verify four scenarios in both languages with real UI, HTTP and stdio MCP calls. For each compare factual values, order and resolvable evidence to an independently specified fixture. Run the CLI as a fourth check. Test stale, empty, sparse, mixed and missing evidence separately.

1. For the latest three posts report measured age, prior support, uncertainty and one controlled experiment per post.
2. Rank up to ten competitor examples independently by raw and relative results. Include coverage, common patterns and counterexamples. Never pad missing results.
3. Produce five weekly concepts with dates, openings and distinct shot instructions. Reuse the [four-brief donor](../../third_party/opencreative/skills/opencreative/SKILL.md) principles of demonstration, switching, experience and doubt. Add a fifth test. Label unsupported ideas as hypotheses.
4. For each Meta ad use known start or first sighting through last observation. Sort by inclusive UTC calendar span, then stable ID. This is a bounded observation window. It establishes neither continuous delivery nor profit. Return three differentiated scripts with references.

**FS07–11.** Package local resources separately from user data. Exercise clean install, first run without network, restart, recovery, upgrade and removal on throwaway profiles. Known-working Windows, Linux and macOS are separate decisions. Gate A requires tested FS03/04/06 behavior with any optional unavailable models clearly disabled. Gate B additionally requires complete component acceptance, provider permissions, multilingual quality, installed platform qualification and independent retest of the same revision. External evidence missing for any required outcome keeps B on HOLD.

Use explicit local provider refresh with source-specific rights, cost, retention, stale-cache and outage decisions. No Volume connection. Postral is the founder’s separate posting tool. Its owner CLI v1 takes UTF-8 JSON. Submit only an operator-authorized draft with brand, id, account and body to a disposable profile. Keep version, links and approval status in Flowstack’s envelope. Repeating an identical request must preserve the draft. No delivery authorization.

Measure end-to-end cold startup, ingestion, resident memory and quantiles at target scales. Local CPU, storage and optional model costs remain even with zero mandatory subscriptions. Preserve reference implementations when measurements fail. Require independent component tests for brand, market, voice, creator, hook, ad, campaign, reporting, classic and account functions before parity. Use the per-row register for dependencies. No live teams, messaging, billing, hosted or remote agent claims from a single-user test. No publishing, deployment or purchase.

## Integration gates and ownership

Use the [FS00–11 dependency table](v2/input/Plan.md). The execution index records actual paths and commands. Freeze a boundary only once its contract tests pass. Missing external inputs yield HOLD on the matching capability, a failed assertion yields FAIL. Neither result authorizes distribution. Source integration can proceed independently with disabled or provisional paths.

|Order|Responsible work and validation target|
|---|---|
|FS00|Lead, docs/flowstack/v2 and this record. Check source hashes, stages and responses.|
|FS01|Lead, coverage.csv and release matrix. Assert P001–P083 with no gaps and verify vendor hashes.|
|FS02|Lead, ledger.py and engine.Store. Run python -B -m unittest discover -s tests -p test_ledger.py for atomicity, replay, duplicates and isolation.|
|FS03|Evaluation owner, tests/founder_eval, engine and ledger. Exercise real predictions with all eligible negatives. Reject mismatched IDs.|
|FS04|Media owner, media.py and tests/test_media*.py. Require 0 ≤ start < end ≤ clip length, assign by midpoint to half-open shots. Preserve original text, compare case-normalized tokens and characters by cohort.|
|FS05|Scenario owner, scenarios.py, studio.js and tests/test_scenarios.py. Use only shared scored rows. Verify counts, order, scripts and gaps.|
|FS06|Lead, app.py, cli.py, ui.js and tests. Run unittest discovery, browser and transport checks against disposable data.|
|FS07|Packaging owner, Windows portable install under an operator-selected directory, profile under local user application data. Require offline install through removal tests.|
|FS08|Provider and integration owners, connectors.py and postral.py. Test cache withdrawal and outage, draft status and idempotency.|
|FS09|Performance owner, native/ and benchmark runner. Measure five or more complete runs per scale including transfer. For adoption require two clip workloads, ten trials each per OS with identical outputs.|
|FS10|Domain owner, research.py and tests. Verify exact semantics before marking each component accepted.|
|FS11|Independent verifier, build manifest and per-platform evidence. Require exact revision and package hash, clean-profile rerun and license inventory.|

Operation identifiers are diagnose, competitors, ideas and meta_ads. Inputs include language (en/ar), optional brand, product and as_of (UTC calendar day). Responses include items, evidence and as_of. Each scenario returns its measured cohort, cited observation IDs and a sparse or stale indication where applicable. Treat latest evidence older than 7 days at the requested date as stale. No fabricated results on empty input. Use an offset and limit on collections at fixed revision, with continuation when applicable. HTTP rejects invalid requests with 400, stale with 409 and storage failure with 503. MCP requires initialize then notifications/initialized, rejects unauthorized mutations and reports operation failures with isError. CLI errors exit nonzero. Recheck the displayed snapshot before any side effect.

The UI is for an operator with local process authority. A client with OS file access already has owner privileges. Keep loopback same-origin restrictions and avoid opening any public listener. Explicitly authorize writes and separate operator-only imports and local draft transfer. Keep cached provider content out of portable workspaces until its deletion rules are implemented.

HTTP source uploads are limited to 32 MiB before base64, timestamp precision to whole seconds. Decimal fractions, missing offsets and out-of-contract metrics are rejected. Store the first accepted event for each unique observation key. A conflicting new value is quarantined. Unchanged replay leaves the revision untouched. Preserve the original immutable runtime schema inventory and extend schemas in memory. No upstream files are deleted. The final evidence report owns exact run commands, statuses and package paths.
