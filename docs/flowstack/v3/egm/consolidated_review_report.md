# Commercial design review

## What this proposes

Flowstack would add an English and Arabic web service where visitors can inspect dated competitor evidence and verified users can start a capped trial. A shared Django service would enforce workspace permissions, consent, quotas and billing across customer requests and scheduled work. This phase would test the customer journey in staging and leave production activation to a separate decision.

## How the existing system works, per this document

V2 runs on an operator’s device, where a local process manages one SQLite profile and its permissions. Its catalog contains 81 operations, some of which depend on local files or devices. Local access cannot establish a hosted customer’s identity or entitlements.

## Decision

Revise the [candidate](../review-target.md), then proceed with isolated engineering under the [revised Master Plan](../../Master-Plan-V3.md). The original draft alone cannot authorize implementation. The revisions settle design choices. Runtime proof remains mandatory before promotion. No external endorsement or approval is implied.

|Reviewed file|Blocker|Major|Nit|
|---|---:|---:|---:|
|docs/flowstack/v3/review-target.md|3|24|5|

Counts before grouping. [Scope](preflight.md) · [Perspective](zoom_out_report.md) · [Comprehension](comprehension_report.md) · [Critics](critic_report.md) · [Reassessment](intermediate_zoom_out_report.md) · [Readiness](implementation_readiness_report.md).

## Actions and disposition

Each target below refers to the unchanged review candidate. The right column identifies the replacement in the Master Plan and the remaining evidence gate.

|Findings|Target|Decision and required proof|
|---|---|---|
|B1, Z3, R1, T1|Technical plan and step 2|Boundaries and authority plus Product contract. Validate verified single-use invites, last owner, anonymous routes and every role.|
|B2, D2, L1, Z2, T3|Overview, steps 3–4 and 7|Storage and test contracts and Payment decisions. Run concurrent final-unit and checkout replay checks. Model full quota costs before pricing approval.|
|B3, D3, Z5, K5|Overview, steps 3 and 7|Recovery decisions. Split personal and tenant exports. Require independent tombstones, offline restore and control tenant proof.|
|D1, C1, C2, I1, S1|Technical plan and step 5|Boundaries and payment decisions. Recheck authority, generation and settlement under lock. Test worker loss, retry and overload.|
|Z1, Z4, C3, K2, K3, T2, L3|Problem and steps 5–6|Product and storage contracts. Require dated comparisons and qualifying hook, no invented changes. Check identical item keys in two tenants and expiry.|
|K4, R2, L2|Overview and steps 3–5|Commercial decision and product contract. Require a supported assistant with live scoped access and later revocation, current social and ad evidence and bilingual tests.|
|I2, K1, R3, S2|Alternatives and steps 1–7|Detailed Implementation Plan and Change inventory. Split mixed concerns. Use separate hosted checks and explicit rollback. Preserve previous local coverage.|

All three blockers have engineering dispositions. Commercial release remains on hold until measured results support those decisions.
