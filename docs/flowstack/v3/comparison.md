# Evidence comparisons and draft review

Use `saas.comparison.compare(workspace, lang="en")` after authorizing the active membership. The dashboard, digest and hosted tool can share up to 20 summaries. Apply the same access and quota checks as the underlying action. Recompute before delivery and suppress any saved preview once evidence is withdrawn or its earliest expiry passes. Escape all evidence when rendering. Source text is untrusted data.

## Reading a card

Each card includes title, before, after, reason, idea, source, evidence, status, kind, ref, trend and expires. Evidence references are in chronological order. The final reference identifies the latest observation. The sources list includes original citations and any additional account attribution citation. The expiry is the earliest supporting cutoff. Gap cards may have no source or only a single observation. Empty collections return an empty list.

- Article cards require a successful recent Wikimedia scan and two adjacent completed UTC dates. The difference is daily article pageviews. A gap, failure or stale result suppresses the comparison. These data establish neither social engagement nor campaign activity.
- Imported observations use the existing ledger projection at the selected workspace revision. Changes to counters compare only the same platform, account and item. A negative number can reflect a correction. Missing counters stay unknown. Changes to reported ad status are independent of changes to copy.
- A campaign flag requires a previously unseen label within retained platform, account, brand and content type coverage, a prior labelled observation, a changed message and a current observation. First appearance in coverage cannot establish a launch date. Historic and expired evidence, relabeling identical copy and repeated labels cannot supply fresh campaign alerts.
- Account relationships require an explicit official or partner designation plus a citation. A partner label records the source's assertion. It cannot prove payment, endorsement or ownership.
- The hook span uses Python Unicode character offsets with an exclusive end in the original text or caption. Video requires timed evidence. The current event format has no timed excerpt, so the report shows that gap. Draft copy is a test hypothesis, with a suggested comparison under equal audience, offer and exposure conditions.

## Pending Postral proposals

The caller must restrict `propose(workspace, ref, brand, account, when, lang="en")` to the workspace owner. Pass a visible eligible card’s latest reference, a Postral brand identifier, either x or threads, and a future whole-second ISO timestamp with an explicit offset. The proposed time must precede both evidence cutoffs. Rebuilding the visible comparison prevents use of an expired pair.

The proposal field holds a pending v1 envelope created by the repository's existing postral.make function. The evidence list preserves both citations outside the single-source envelope. The schedule contains only the suggested time. Feedback separates observed movement from the still-unknown result of a controlled test. There is no transport, CLI, scheduler or publication call. Confirm data rights, brand mapping and separate owner approval before any future handoff.

Run `python -m django test saas.test_comparison --settings=saas.test_settings`. These fixtures check logic and tenant boundaries. Live source rights, false alert rates, effectiveness and actual Postral transfer remain unqualified.
