# REA-12 · Entity relationships

**E · Model and verification.** The [full diagram](entities.mmd), [dictionary](dictionary.csv) and [executable SQLite DDL](concept.sql) define the proposed expanded store. Text IDs are opaque and scoped to a workspace below the membership boundary. Dates are calendar dates and timestamps are UTC. Real-valued rates must be finite. Arbitrary external IDs are strings.

```mermaid
flowchart LR
 Org --> Workspace --> Membership --> User
 Workspace --> Brand --> Product --> Campaign --> Ad
 Brand --> Account --> Post --> Observation --> Snapshot
 Creator --> Account
 Ad --> Observation
 Post --> Asset --> Video --> Shot
 Video --> Transcript
 Post --> Annotation --> Topic --> Trend
 Annotation --> Format
 Post --> Hook
 Post --> Comment --> Evidence
 Product --> Review --> Evidence
 Brand --> Watch
 Brand --> Memory
 Report --> Recommendation --> Evidence
```

A paid placement may share a post with organic activity. Preserve both by attaching a nullable ad to an observation. Require a matching post for that ad. A missing counter differs from zero. Preserve reductions as later facts, since platform corrections are possible. Derive aliases only from confirmed mappings. A creator can control many accounts, and an independent account may have no brand link. The same asset can occur in several ordered carousels.

The generated DDL was loaded in memory and a cross-workspace product insert was rejected. Foreign keys must be enabled for **every** SQLite connection. This was a structural check. Live ownership, source permission, redaction and scheduled deletion need separate enforcement.
