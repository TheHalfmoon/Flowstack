# REA-20 · Creator intelligence

**B · Context U002,U006. F · Private implementation.** Creator and brand discovery need different denominators. An account in an export is a candidate, not proof of a paid relationship. Multi-platform identity matching requires explicit links.

**E · Independent model specifications.** Costs are per collection with n input rows and k result groups. References are candidate libraries. Only the local test record establishes execution.

## A14 · Competitor discovery

From topic, self-declared brand, return companies active on topic.

- **Rule** — rank by matching post count then name. Remove own brand when choosing alternatives.
- **Reference and cost** — collections.Counter, O(n + k log k).
- **Acceptance experiment** — holdout category with same brand name, test exact comparison.

## A15 · Creator discovery

From account, channel and annotated feedback, return smoothed intent share.

- **Rule** — (1 + high-intent comments)/(2 + all comments), require at least one comment, show sample size.
- **Reference and cost** — collections.defaultdict, O(n + comments + k log k).
- **Acceptance experiment** — ensure unreviewed accounts are unranked and repeats do not dominate.

## A16 · Audience relevance

From user intent and record text, return matching fraction.

- **Rule** — token set intersection over query tokens after case and Arabic orthographic normalization.
- **Reference and cost** — re, unicodedata, O(text size).
- **Acceptance experiment** — compare diacritics, no query and near-miss vocabulary.
