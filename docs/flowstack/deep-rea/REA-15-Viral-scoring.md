# REA-15 · Viral scoring

**B · Context U007. F · Private implementation.** Public qualifying examples describe relative reach. The platform-wide ranking function, minimum cohort and treatment of promoted posts are unknown.

**E · Independent model specifications.** Costs are per collection with n input rows and k result groups. References are candidate libraries. Only the local test record establishes execution.

## A01 · Viral discovery

From views, post type, platform, account, date, return descending multiple with supporting IDs.

- **Rule** — sort eligible items by R then stable ID, keep the rest visibly unscored.
- **Reference and cost** — statistics.median, O(n log n after scoring).
- **Acceptance experiment** — precision at 10 vs blinded analyst selections.

## A02 · Outlier detection

From current views v and matched history, return reach lift R.

- **Rule** — R = v / median(history), flag R ≥ 3. Compare log-MAD in long histories.
- **Reference and cost** — SciPy median_abs_deviation, O(n for fixed window).
- **Acceptance experiment** — seed spikes and quiet controls, count false alerts.

## A03 · Account baseline

From same account, brand, channel and creative type, return denominator and cohort IDs.

- **Rule** — latest 12 distinct prior dates, median per day then median of days, minimum 3 dates, no zero imputation.
- **Reference and cost** — Python statistics + collections, O(n log n).
- **Acceptance experiment** — perturb future and tied rows, verify invariance.
