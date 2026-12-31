# 9 · Implementation readiness

Three fresh reviews of [Detailed Implementation Plan](../review-target.md#detailed-implementation-plan) lines 21–28, with feature and two context documents. No missed assigned target reads reported. Code review inspected the V2 files below and the 83 entries selectively. It verified the catalog count statically, did not independently certify the prior branch or the chapter count and ran no tests. The original implementation plan needs revision.

|ID|Level|Step|Required correction|
|---|---|---|---|
|B1|Blocker|2–3|Pin constraints, invitation transitions, seven roles and public exceptions.|
|B2|Blocker|3–4|Name sandbox, quota periods, grace, expiry, retries and duplicate settlement.|
|B3|Blocker|3 and 7|Define an independent erasure log, offline restore, object reconciliation and two-tenant proof.|
|I1|Major|5|Specify provider contracts, lease recovery, idempotent deliveries and permitted client tools.|
|I2|Major|1–7|Identify the change set, commands, migration, tests and rollback.|
|K1|Major|1–7|tests/clients.py lines 78–122 target local boundaries. Require separate hosted checks.|
|K2|Major|2–5|ledger.py lines 100–142 and 186–232 and storage.py lines 72–94 require scoped immutable facts, deterministic sequence, cutoff and archive.|
|K3|Major|5–6|ledger.py lines 8–14 and 40–42 rejects extra fields. Add acquisition, expiry and failed attempts alongside normalized records. Distinguish failed from empty.|
|K4|Major|3–5|operations.py lines 5–7, engine.py lines 202–214 and research.py lines 189–193 require canonical scope, action and replay checks. Exclude capacity setters.|
|K5|Major|3 and 7|withdrawal.py lines 5–12 and 55–58 cannot reverse a restored backup. Prevent queued delivery and restored object access.|
|T1|Major|2 and 5|Limit the tenant rule to private workspace resources.|
|T2|Major|6|Replace vague coverage language with dated results and disabled actions.|
|T3|Nit|7|Identify scales and utilization.|
