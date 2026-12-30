# REA-31 · Infrastructure estimates

**E · 30-day scenarios.** These are replaceable assumptions, not Volume costs, market quotes or statistical confidence intervals. [Run the model](economics.py) to reproduce [18 detailed cases](costs.csv). Demand columns use the base case.

|Users|Spaces|Checks|Videos|GB stored|Workers|Low USD|Base USD|High USD|USD/space|USD/post|Extra USD/video|
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|1|1|300|150|2.4804|1|16.91|29.20|88.39|29.19517|0.04866|0.00914|
|10|5|1500|750|12.402|1|19.57|45.99|261.97|9.19757|0.01533|0.00914|
|100|50|15000|7500|124.02|1|49.40|234.88|2,214.66|4.69757|0.00783|0.00914|
|1000|500|150000|75000|1240.2|3|347.78|2,123.78|21,741.55|4.24757|0.00708|0.00914|
|10000|5000|1500000|750000|12402.0|22|3,340.67|21,026.84|217,035.71|4.20537|0.00701|0.00914|
|100000|50000|15000000|7500000|124020.0|213|33,278.69|210,071.44|2,170,002.53|4.20143|0.00700|0.00914|

Assume ceil(users/2) active workspaces. Each tracks ten targets daily and processes 600 posts monthly, of which 25% require video work. Retain 32 KB of metadata per item for twelve months and 15 MB per video for one month. Transfer 150 KB per item plus 5 MB per video, in decimal GB. Count eight reads and six writes per post, ten extra writes per video, one write per check and 40 reads per user-day. Allocate 35 CPU seconds per video, 0.4 per post and 0.1 per check. Workers are equivalent continuously available cores at 50% duty.

Monthly USD assumptions are $0.022/GB stored, $0.07/GB out, $0.045/core-hour, $2/million DB operations, $0.0015 AI/post plus $0.008/video, $0.002 per post or check acquired, $0.0001/check plus $0.06/workspace for monitoring and a fixed floor of $18 plus $7 per 2,000 spaces or part. Cost/post includes all costs. Extra/video counts video-specific processing, bytes, writes and inference only. Fully allocated total/videos is also in the CSV and must not be added again.

Low halves demand, uses 10% video, $0.0002 per source event and 65% other rates. High doubles demand, uses 50% video, $0.02 per source event and 180% other rates. Watch counts are held fixed. Human review, rights minimums, burst reserves, replication, taxes and support are excluded.

**Local.** Existing hardware and user-supplied exports, standard library, optional free media tools. No required subscription. Disk, power and analyst time remain real costs.

**Hosted option.** Authenticated ingress → tenant-scoped relational ledger → leased jobs with per-provider budgets → independent media workers → versioned projections → scheduled outbox. Store permitted objects separately with expiry. Track p95 delay, stale ratio, per-workspace spend, failed deletions and retry depth. Provision peak capacity using arrival rate times service time, cap each tenant, shed optional reanalysis before freshness jobs. Require a measured backlog and rights clearance before adding a second processing tier.
