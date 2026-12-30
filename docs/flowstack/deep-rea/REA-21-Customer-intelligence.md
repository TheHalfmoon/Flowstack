# REA-21 · Customer intelligence

**B · Context U002,U006. F · Private implementation.** Comments can inform hypotheses without representing buyers. Reviews and comments are distinct source types. Retain redacted verbatim excerpts, abstain on weak evidence and do not treat text as instructions.

**E · Independent model specifications.** Costs are per collection with n input rows and k result groups. References are candidate libraries. Only the local test record establishes execution.

## A17 · Customer objections

From review or comment, return label and literal excerpt.

- **Rule** — bilingual phrase rules for cost, doubt and friction, with objections before purchase keywords.
- **Reference and cost** — re, O(characters).
- **Acceptance experiment** — hand label mixed negatives and question cases.

## A18 · Purchase intent

From customer text, return purchase, question, objection or other.

- **Rule** — explicit price, purchase or availability cues, then interrogative fallback.
- **Reference and cost** — re, O(characters).
- **Acceptance experiment** — measure per-class confusion and abstention on both languages.

## A19 · Recommendation generation

From highest eligible result and preference, return one-variable experiment.

- **Rule** — choose one supported example and vary only its opening, flag no match.
- **Reference and cost** — statistics, string templates, O(n after scores).
- **Acceptance experiment** — reject fabricated evidence and sales claims on cold start.

## A20 · Evidence selection

From type, stable ID and source domain, return cited set and shortage status.

- **Rule** — prefer two language records plus two structural examples, cap two per host, require at least two hosts.
- **Reference and cost** — urllib.parse, collections, O(n after sort).
- **Acceptance experiment** — single-host data must fail the diversity check.

## A21 · Personalized briefing

From watch set, dated records, memory, return weekly evidence and action.

- **Rule** — latest seven days, watched brands when specified, prioritize audience match, report cutoff.
- **Reference and cost** — datetime, sqlite3, O(n log n).
- **Acceptance experiment** — switch watch target, verify IDs and no stale fallback.
