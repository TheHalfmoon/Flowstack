# REA-16 · Trend discovery

**B · Context U006,U007. F · Private implementation.** Public pages describe dated category discovery. A topic with a single enthusiastic publisher can look like a market trend. Report breadth separately and expose both denominators.

**E · Independent model specifications.** Costs are per collection with n input rows and k result groups. References are candidate libraries. Only the local test record establishes execution.

## A04 · Topic discovery

From dated topic labels, return emerging topics.

- **Rule** — group by normalized topic, active in the last 7 calendar days.
- **Reference and cost** — collections.Counter, O(n).
- **Acceptance experiment** — hold back a planted topic until its first event.

## A05 · Trend ranking

From current count c, prior p, distinct accounts a, return directional priority.

- **Rule** — log2((1+c)/(1+p)) × log2(1+a), sorted descending.
- **Reference and cost** — math.log2, O(n + k log k).
- **Acceptance experiment** — compare to count-only on rising, shrinking and constant controls.

## A06 · Saturation estimate

From topic adopters a, monitored active accounts A, return sample concentration.

- **Rule** — a/A within current window, never market share. Compare to HHI to isolate concentration.
- **Reference and cost** — collections.defaultdict, O(n).
- **Acceptance experiment** — test one account repeat vs broad adoption and empty window.
