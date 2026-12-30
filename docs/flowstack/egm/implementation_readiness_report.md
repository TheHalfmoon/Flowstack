# Stage 9 · Readiness

**Fail on reviewed draft.** Scope is Research-design.md, Detailed Implementation Plan, lines 17–25, with the feature range as read-only context. All three reviewers completed.

|ID|Severity|Finding on Detailed Implementation Plan|
|---|---|---|
|P1|Blocker|Lines 19–23 omit import variants, types, SQLite row, state replacement and stale writes.|
|P2|Blocker|Line 23 leaves ranking windows, smoothing, denominators, missing data and tie rules open.|
|P3|Blocker|Lines 21–25 need HTTP and JSON-RPC schemas, error handling and a complete tested sequence.|
|P4|Major|Lines 19–25 need exact files, phase checkpoints and runnable assertions.|
|P5|Major|Line 25 needs bilingual examples, evidence diversity, four named angles and failure handling.|
|P6|Major|Line 25 needs frame format, kernel bounds, command, adapters and measurement protocol.|
|K1–K5|Major each|Codebase review independently identified P4, P1, P3, P2 plus evidence rules, and P6 respectively. Explicitly reuse sample.py and the existing media experiment. Separate parent-process measurements from FFmpeg.|
|W1–W2|Major each|Style review found an unsupported recovery claim at line 19 and ambiguous scoring at line 23.|
|W3|Nit|Line 25 should specify what the analyst sees with insufficient sources.|

No release sign-off. Remediation is evaluated against the implementation addendum and regression tests separately.
