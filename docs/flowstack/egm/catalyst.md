## Stage 5 · Inventive Catalyst

### Major · Advisory · A stale action can cross collections

**Affected scope** — `docs/flowstack/Research-design.md` (lines 13–15, Success and alternative, and lines 19–23, Detailed Implementation Plan). Shared storage for the browser and JSON-RPC client.

**False compromise** — The plan checks the revision on replacement alone. One analyst can leave a browser tab open on collection A, replace A with B through the other client, then mark a format tested in the old tab. If B reuses an ID, even an atomic write can attach A’s outcome to B. This breaks the stated requirement for zero cross-collection references.

**Proposed resolution** — Use the existing domain layer as an intermediary. Return the revision with reads and require it on every collection-dependent write through either client. Compare and update in one transaction. On mismatch, preserve the current collection and ask the client to refresh. Test the two-client sequence with a reused ID and check that B is unchanged.

**Secondary liabilities** — Both clients must carry revisions and handle conflicts. A single revision for the whole row can force a refresh after an unrelated change.
