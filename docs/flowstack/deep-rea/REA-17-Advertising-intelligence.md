# REA-17 · Advertising intelligence

**B · Context U002,U006. F · Private implementation.** Public material discusses active and stopped ads. Observability of the first and most recent sighting depends on scan history. Neither duration nor creative reuse verifies spend, margin or return.

**E · Independent model specifications.** Costs are per collection with n input rows and k result groups. References are candidate libraries. Only the local test record establishes execution.

## A07 · Ad ranking

From paid type, first date, last observed date, return longest observed spans first.

- **Rule** — use inclusive calendar span, then views. Keep explicit status and missed scans separate.
- **Reference and cost** — datetime.date, O(n log n).
- **Acceptance experiment** — check frozen order across ties and dates.

## A08 · Ad longevity

From dated endpoints, return span in days.

- **Rule** — 1 + last − first. One sighting yields 1. Interval may contain gaps. Use Kaplan–Meier only with valid event censoring.
- **Reference and cost** — datetime, lifelines, O(n).
- **Acceptance experiment** — test same-day, invalid end and active right censoring.
