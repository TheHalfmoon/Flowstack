# Continuous engineering evidence

**Release HOLD.** This review follows [research revision 160c0a1](https://github.com/TheHalfmoon/Flowstack/commit/160c0a11e3603b1d1d1b1415d1259f5819da7d39) and [its earlier checks](follow-up.md). It changes neither the historical qualification file nor the frozen prediction criteria. [Component findings](matrix/current.md) link the implementation and checks for each ID. See also the [external dependency register](external.md).

## Execution boundaries

The standalone check used a GitHub source archive in memory. File contents were compared to the Git tree before execution. The test harness loaded the source modules without installing them, redirected temporary database names to shared in-memory SQLite, and excluded physical installation, concurrent file access, FFmpeg playback, browser interaction, sockets and real SDK subprocess checks. This run is supplementary to the pinned [verification workflow](../../.github/workflows/verify.yml).

- At [application revision 0e4deb4f2](https://github.com/TheHalfmoon/Flowstack/tree/0e4deb4f2000032ceadadd405293f66a7ae6b158), 145 in-memory checks passed. The tests checked the Python daily reference against exact rational medians. Two native report verifier tests produced sample confirmation messages with no SHA because they use fictional reports. They do not count as compiler or runner evidence. No compiled daily kernel timing or native pass is inferred.
- [In-process comparison](../../tests/test_inprocess.py) exercised 81 registered operations including aliases through JSON-RPC stdio framing, the HTTP parser and response writer, and CLI argument parsing on three independently seeded databases. All responses and settings, observations and journal state agreed. The fixture removes the generated proposal UUID before comparison. The mock media file stands in for a reviewed attachment. No real media was uploaded or published.
- [Actual transport comparison](../../tests/clients.py) remains separate. Use the CI dependencies on a fresh checkout. Run Python unittest discovery with the tests directory, the founder evaluator tests, both installed lifecycle tests on their respective platforms, and all browser and transport steps. A successful in-process comparison does not certify a host, package or network transport.
- Isolated JavaScript checks exercised English and Arabic rendering functions, inclusive dates, reset, canceled late responses, recovery and empty results. Canvas and download simulations verified numeric crop bounds, ZIP structure and CRC. Real PNG comparison, keyboard playback and desktop file dialogs require the browser and device checks.
- No commercial product code was imported. The original Deep REA evidence and the 15 pinned MIT files stayed unchanged. Changes reuse the existing Flowstack ledger, operations, adapters, evidence references and report engine. New logic is independent. Third-party datasets remain under their own terms.

## Decisions and corrections

|Area|Observed issue and decision|Required follow-up|
|---|---|---|
|Research and scoring|IDs distinguish same-name brands and independent taxonomies. Exact offer and author checks now compare both brands in one call. Creator intent counts distinct normalized wording within each post. Raw count remains available. Four independent cases covered leap-day interval boundaries, creator ordering, duplicate wording and audience deletion.|Test entity reconciliation with authorized cross-network identifiers. Validate labels by locale. Never infer purchases from comments.|
|Campaigns|A test pair holds the release window, post-opening script and opening visual fixed. The two candidate lines carry example IDs or an explicit absence. Record separate non-overlapping trial batches. Group by metric, hypothesis and variant before summing numerators and denominators. Wilson intervals are descriptive under independent binary trials.|The tool cannot verify randomization, overlapping batches, power or ad spend. No automated winner or causal conclusion.|
|Membership|Viewer and delegated scopes cannot manage roles. The host retains the one-use confirmation handle. The service rechecks membership and target versions. The six role tests parse actual form fields and cover expiry, cancellation, stale context and replay.|Verified host identity, full workspace enforcement and installed UI review remain open. No role route is exposed to unauthenticated callers.|
|Withdrawal|A reviewer reproduced a padded legacy handle surviving removal and earlier backups surviving a chain of restores. The fix normalizes handles and maintains local lineage including partial removal. Tests retain independent data and reject known prior snapshots and related history IDs.|Both removal scopes clear all profile settings, saved drafts, reports and journals. A selected account leaves other observations. Existing separate copies, different databases, rewritten backups, provider caches and media remain outside the guarantee. No physical wiping claim.|
|Native gates|A failing PowerShell native command could be hidden by a later successful command. The workflow separates steps and checks each result and trial digest. Reports record compiler versions, source and library hashes and head and runner revisions.|Measure actual builds. Keep Python authoritative until the workload threshold and correctness checks pass.|
|Consent and payment|The offline state machines exercise approval, suppression, retry, cancellation, settlement and credit release. The policy catalog contains synthetic prices. A local stub cannot qualify an externally connected service.|No external communications, account changes, charges, publishing or launch. See the dependency register.|

## Data evidence

The [frozen Wikimedia design](attention-freeze.md) preceded the [independent acquisition](attention-results.md). The historical series cover eight articles, four English and four Arabic, with 11,696 dated observations. No threshold was retuned. Labels describe next-day attention only.

|Cohort|TP|FP|FN|TN|Precision|Recall|Interpretation|
|---|---:|---:|---:|---:|---:|---:|---|
|English Wikipedia|2|1|7|1746|66.67%|22.22%|Cost 9 versus 8 for the simple rule. Below the positive count floor.|
|Arabic Wikipedia|0|1|0|1755|0%|Undefined|No positives in the holdout.|
|US YouTube chart retention, historical|54|10|187|77|84.38%|22.41%|Selection-biased proxy ending in 2018.|
|Constructed 3× test|24|0|1|175|100%|96%|Artificial test cases only.|

The [historical import](recheck-data.json) contains 2,839 retained workspace records across 1,025 accounts with a last date of 2018-06-13. No current provider freshness or production spike accuracy follows. Historical [FLEURS measurements](../flowstack/v2/media/README.md) gave 49.24% Arabic and 16.13% English word error on six readings per language. Artificially spliced pairs gave 70.31%. No Saudi or natural mixed-language recordings have been qualified. No recognition weights were fetched for this work.

## Performance and distribution

The previous [Windows end-to-end profile](benchmark.json) used five processes per size. These are historical application measurements, distinct from native daily scoring. The p95 is the maximum of five trials.

|Records|Median / p95, s|Median rows per second|Peak process bytes|
|---:|---:|---:|---:|
|1,000|1.182 / 1.479|846|33,763,328|
|10,000|7.890 / 18.864|1,267|78,118,912|
|100,000|40.677 / 143.717|2,458|457,728,000|
|1,000,000|Pending|Pending|Pending|

The [prior 114-pair comparison and media workloads](../flowstack/v2/performance/README.md) produced cuts and motion p95 improvements respectively of 10.57% and 4.83% for C, 10.98% and 1.32% for C++, and 16.32% and 1.73% for Rust. None met a consistent 20% threshold. The new [native experiment](../../native/metrics.py) adds 519 daily case batches covering 56,674 rows, 12 invalid inputs and 328 extra frame pairs plus unequal-length rejections per backend. Five fresh-process trials per backend at each scale include peak resident memory, throughput, full result digests and p95. They are pending actual compiled execution.

The verification workflow builds unsigned test artifacts only. Prior Windows and Linux evidence belongs to earlier revisions. macOS remains unqualified. No new package, signed release, paid capacity, public product service or production delivery is claimed.
