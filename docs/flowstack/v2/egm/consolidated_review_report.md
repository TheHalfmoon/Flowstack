# Google EGM · Flowstack V2

Independent classic reviews of [one frozen draft](../review-target.md), using the installed EGM 0.2.0 standards and ten fresh reviewers. This is an internal engineering review. No Google certification or endorsement. [Scope](preflight.md).

|Stage|Blocker|Major|Nit|
|---|---:|---:|---:|
|[5 · Perspective](zoom_out_report.md)|1|5|0|
|[6 · Comprehension](comprehension_report.md)|0|4|1|
|[7 · Feature](critic_report.md)|1|5|3|
|[8 · Reassessment](intermediate_zoom_out_report.md)|1|3|0|
|[9 · Implementation](implementation_readiness_report.md)|3|14|1|
|Raw findings including overlaps|6|31|5|

## Intent check

## What this proposes

Flowstack V2 would preserve dated observations in a local SQLite workspace and use comparable histories to explain rankings. A strategist could diagnose three posts, rank ten competitor examples, develop five filming concepts and assess Meta placements with three script variants. Every interface would preserve evidence IDs, and the operator would control imports, optional processing and offline handoffs.

## How the existing system works, per this document

V1 replaces a single document of up to 5,000 rows and retains one snapshot per post. It groups posts by publication day, so it cannot compare performance at the same age. Its Python and SQLite functions support HTTP, stdio and a bilingual browser. Known issues include stale backups and agent metadata, lossy browser decoding and rounding near the 3× threshold.

## Resolution against [Master Plan V2](../../Master-Plan-V2.md)
|Findings|Required resolution and validation|
|---|---|
|Z1 I1 D1 X1 R1 K2 K3|Exclusive data modes, globally unique citation IDs and normalized typed import. Preview, atomic write, replay, retrieval beyond the visible page and restore tests under FS02.|
|I2 T1 S1 R6 K6|Pinned metadata and exports. FS06 checks initialization, conflicts, schema, sizes, packaged resources and agent authorizations.|
|Z2 Z3 C3 D2 X2 R2 U1|Shared cutoff and age semantics, exact arithmetic and arrival version. Compare both rules on the same case IDs under the predeclared evaluation freeze.|
|C1 C4 D3 S2 T2 T3 X3 R3 K4|Numbered scenario outputs, ad bounds, missingness and language requirements. Verify against independent fixture expectations and the 24 mandatory runs plus CLI.|
|X4 R5 K5|Explicit media intervals and link to evidence. Require shot and correction persistence and independent speech scoring.|
|I3 C5 D4 R7 K7 U2 U3|Disabled-by-default providers, cache removal, operator-controlled draft only, fixed benchmark gates and target-specific holds.|
|C2 R4 K1 U4|Link inventories, separate work orders and maintain an execution ledger on the tested revision.|

**Disposition.** The review draft alone is insufficient. The lead accepts the revised decisions and authorizes implementation under the explicit test gates. No product, platform or external service is qualified by this decision.
