# REA-27 · Brand memory

**B · M005, M007–M009** The account material connects brand voice, audience and preferences to sessions and briefings. It describes an initial read, later user corrections and a distinct production-status action. The latter is intended to avoid resurfacing work already filmed. **F · M014** Storage engine, embedding use, conflict precedence, retention period, deletion effects, cross-workspace visibility and actual suppression behavior remain unknown.

## Independent model · E M015–M016

Store explicit preferences separately from observed market facts. A marketer’s desire for a low-price message is neither a factual price nor evidence of a discount. An inferred preference should remain a proposal until confirmed. Keep production outcomes separate from durable brand identity.

| Record | Proposed minimum information | Read rule |
| --- | --- | --- |
| Preference revision | Workspace, brand, key, value, locale, source, actor, revision, validity interval | Resolve exact brand and locale first, then explicitly permitted defaults. Do not borrow another brand’s facts. |
| Claim evidence | Claim, permitted territory, source reference, verification status and expiry | Exclude expired or unverified claims from factual copy. A preference cannot override this. |
| Format disposition | Brand, format, decision, timestamp, reason, optional experiment and outcome window | Check latest applicable decision before suggesting repeats. Keep a manual override visible. |
| Report context | Workspace, report cutoff, preference revision IDs and evidence IDs | Preserve reproducibility while honoring later removals and access changes. |

### Local contract and production extension

The independent `memory` contract exposes read and save. The contract does not guarantee revisions, deletion or locale selection. The `outcome` contract records a format and status. A saved status by itself says nothing about whether downstream recommendations respect it.

For a hosted implementation, authorize the active workspace and brand, validate the preference key and compare the expected revision before appending. A conflict should return the current revision for explicit reconciliation. Record supersession rather than silently rewriting past decisions. Redact deleted values from derived caches and pending drafts. Keep the minimal audit marker only where permitted.

### Arabic-native qualification

A fictional client sets a general preference for concise copy, then specifies Gulf Arabic for social clips and Modern Standard Arabic for reports. A creator’s quoted Egyptian Arabic must retain its original wording and be labeled as a quote. Store the normalized text used for retrieval separately. Never let a translation change a product claim. Preserve numerals, URLs and timestamps in mixed-direction layouts with directional isolation.

**Tests proposed** · Save and read one preference across two sessions. Check another workspace returns no matching value. Submit a stale edit and require a conflict. Expire a claim and confirm the next draft omits it. Record a rejected format, regenerate the shortlist and check that any repeat has an explicit override. Render both Arabic variants and review them with an Arabic speaker. Distinguish schema validation from editorial acceptance.
