# REA-11 · Data architecture

**E · Proposed design.** U005 describes public processor roles. That disclosure cannot establish a physical schema, tenancy model or retention period for every dataset. The two designs here serve different scales.

The local pilot stores one validated collection with its own revision. A replacement clears preferences and watches in the same transaction. Keep the original export separately until verified. In the hosted candidate, [concept.sql](concept.sql) models canonical facts independent of the raw object store. A source adapter records the rights basis, capture clock and digest before deriving any signals. A redaction step separates language samples from identifiers. An analysis job can replay the same cutoff and algorithm version without rewriting history.

|Query|Access path and failure handling|
|---|---|
|Account baseline|Workspace and account, then descending publication time. Select metric snapshots available at the report cutoff. No compatible history means no denominator.|
|Prior observation|Post and descending observed time, plus source. Use captured time as the knowledge clock for late backfills.|
|Due watches|Claim next_at in small batches with a lease. Unique workspace and brand. On provider failure show last good time and retry within provider limits.|
|Erasure|Find evidence by expiry, enumerate dependent support links, retract reports, then remove references and objects. Log opaque counts only.|

Migration proposal. Export a snapshot and its row counts, allocate an organization and workspace, map external IDs deterministically, load principals and entities before edges, then run foreign-key, per-account aggregate and report comparisons at a fixed cutoff. Stop on any mismatch. Keep original data read-only until rollback expires, respecting deletion requests in both stores. PostgreSQL deployment additionally requires tenant policies and a worker isolation test. Composite keys alone do not authorize reads.
