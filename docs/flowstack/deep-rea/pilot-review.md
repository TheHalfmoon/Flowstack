# Team L · Independent local pilot check

**2026-12-30 · Functional review only.** I compared the [draft findings](../egm/consolidated_review_report.md) with the [implementation addendum](../Implementation-addendum.md), code and fresh runs. I found no remaining blocker in the local scenarios tested. The original draft decision stands. This review grants no release approval.

| Draft concern | Independent result |
|---|---|
| P1 · Replacement and recovery | Two concurrent replacements at one revision produced one commit and one conflict. A 33rd record in one group on one day failed atomically. Exactly 32 succeeded and changed collection identity. Clearing and restoring via HTTP reproduced the original backup and stdio answers. A second SQLite file retained separate watch and collection state. |
| P2 · Ranking | A 14-date fixture excluded day 1 and both current rows. Two observations on day 8 yielded a median of daily medians of 80. With a 100,000 baseline, both 299,999 and 300,000 displayed 3×. Only the latter qualified. |
| P3 · Clients | Nine loopback HTTP and stdio results matched, including evidence lookups, ads, absent queries and both sprint languages. The [suite](../../../tests/test_engine.py) and [creative cases](../../../tests/test_creative.py) passed all 14 tests. The [separate schema check](check-concept.cjs) rejected five invalid writes on Node 24. |

**Findings corrected and retested.** Lookup now resolves imported hooks through 2,048 characters. Imports reject nonnumeric and out-of-range ports. Missing tool names and non-object arguments return −32602. The library now sorts ad searches automatically by observed span, views and ID. I executed the library results function in Node, including a diacritic-insensitive Arabic query and an explicit sort override. I did not exercise browser downloads or rendering in this review.

**Limits.** The [5,000-row evaluation](analytics-evaluation.json) reproduced all results except timings. It detected 24 of 25 planted spikes with zero false positives in 200 held-out rows. English labels matched 9 of 12 examples and Arabic 10 of 12. These small synthetic sets cannot establish field accuracy. Four generated briefs per language still require editorial review. I reviewed the [native measurements](REA-32-Native.md) without rerunning them. They support keeping Python as the default. Rights, representative language testing and deployment remain open.
