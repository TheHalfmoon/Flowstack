# REA-34 · Implementation designs

**E · Three decisions under test.**

1. **Single local document.** One SQLite row gives atomic replacement and cheap portability for a bounded collection. The expected trade-off is full-document decoding on every read, and serializing calls that may write. Measure a 5,000-row reconstruction before splitting storage. Move to the proposed relational model only for incremental updates, concurrent tenants or longer histories.
2. **Deterministic analysis.** Reduce imported events to scored records, then project the same domain functions into a local web client and a standard-input process. An evidence ID is meaningful only with its collection. Keep the source rows in draft exports. Prefer a visibly weak suggestion to fabricated context. Use rules for the baseline before tuning a learned model.
3. **Independent optional media command.** Raw media stays outside the database. Media tools consume trusted local files, emit timed facts and may feed human-reviewed annotations back through imports. No automatic translation, publishing or provider account linkage.

**A · L001 L003 L004 L010–L012.** See the [implementation addendum](../Implementation-addendum.md) for row contracts, local tools, recovery and tests. No third-party data runtime. The source archive includes the separate MIT reference tree for audit only.

## Adverse cases

A user might replace the collection from another tab while a draft is open. Reject stale calls and retain portable evidence with the draft. An advertiser might disappear between two observations. Keep span and explicit source status distinct. A model could infer a product claim from a sample comment. Constrain generation to demonstrations with a visible evidence or hypothesis status. Any future hosted workflow requires provenance, permissions, finite retry budgets and a manual release step.
