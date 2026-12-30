# REA-19 · Format intelligence

**B · Context U006,U007. F · Private implementation.** A structure can recur across unrelated categories. The public material distinguishes formats from individual examples. Exact clustering features and embedding models remain unknown.

**E · Independent model specifications.** Costs are per collection with n input rows and k result groups. References are candidate libraries. Only the local test record establishes execution.

## A12 · Format discovery

From provided format and source records, return counts, breadth and example IDs.

- **Rule** — group normalized labels, rank by distinct account count then frequency.
- **Reference and cost** — collections, O(n + k log k).
- **Acceptance experiment** — vary casing, compare manual labels and unique accounts.

## A13 · Creative patterns

From format plus opening family, return candidate repeatable pair.

- **Rule** — frequency of the pair, show representative IDs rather than implying causation.
- **Reference and cost** — collections.Counter, O(n + k log k).
- **Acceptance experiment** — plant two questions under one format and one direct control.
