# REA-13 · Data acquisition strategy

**E · Delivery policy.** Inputs are analyst-created examples or data for which the workspace has analysis rights. Treat U001 as a restriction on hosted use. No borrowed account, hosted feed or competitor service is necessary for this pilot. The MIT donor is tracked separately. A social link alone does not establish reuse rights.

|Feed|Admission and identity|Refresh target and degradation|Proposed expiry, subject to shorter license|
|---|---|---|---|
|Manual export|Operator confirms scope, validates type, ID, date, text, attribution|On demand. Show the latest represented date, never claim live coverage|Keep until replaced or locally removed|
|Licensed performance|Provider agreement, workspace + channel + account + external ID|24 h. Preserve failed attempts independently, warn past 36 h|12 months of counters|
|Ad status|Provider ID and explicit status. Preserve intervals between sightings|Daily. Missing is unknown, never stopped|90 days of evidence|
|Comments and reviews|Allowed use and redaction, source-local ID. Remove personal handles before analysis|At authorized refresh, never continue after revocation|30 days raw, derived quotes inherit deadline|
|Local video|Explicit media rights, digest plus decoder version|Reprocess on version change, keep original timestamps|Temporary samples by default. Delete derived material on erasure|

An adapter must declare purpose, allowable fields, deletion path, quota and clock. Reject contradictory IDs, collapse identical delivery retries by source event key and digest, and flag changed content as a new revision. Never collapse two different posts by visual similarity. Append snapshots with capture time so historical reports can be reproduced as originally known or separately recomputed. Compare like-for-like post ages in production. The pilot has one observation per row and cannot remove age bias. Test late arrival, revoked rights, repeated pages and out-of-order provider responses before enabling a feed.
