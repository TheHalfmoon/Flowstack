# Commercial model and price decision

2026-12-30 · USD per month unless stated · planning only

Keep the three monthly prices in testing. Hold the ten-month annual offer, particularly on Scale. At full advertised capacity and 100 accounts, monthly plans clear an illustrative 70% gross margin hurdle. Annual Starter and Scale miss it. Small discounts, retries or extra pages can erase the monthly headroom. There is no evidence of demand, willingness to pay, merchant approval, contracted data rights or measured workload in this study.

[Payment routes and regulatory checks](payments.md) · [88 scenarios](scenarios.csv) · [Model](../../../../tools/economics.py) · [Tests](../../../../tests/test_economics.py)

## Paying accounts

A cohort has six Starter, three Pro and one Scale account, one workspace per account. Every competitor is checked daily for 30 days, all included seats are active, and 40% of the monthly lookup allowance is used. All subscriptions renew successfully. This gives 15 tracked targets, 2.5 seats, 300 lookups, 450 checks and $64 MRR per average account. A target means one tracked slot, even if another workspace watches the same competitor. The base uses Paddle's headline tariff as a reference.

|Accounts|MRR|ARR|Processing|All direct costs|Gross profit|Margin|Cost/account|Cost/target|
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|10|640|7,680|37|154.28|485.72|75.89%|15.43|1.03|
|100|6,400|76,800|370|1,272.83|5,127.18|80.11%|12.73|0.85|
|1,000|64,000|768,000|3,700|12,458.25|51,541.75|80.53%|12.46|0.83|
|10,000|640,000|7,680,000|37,000|124,312.50|515,687.50|80.58%|12.43|0.83|
|100,000|6,400,000|76,800,000|370,000|1,242,855|5,157,145|80.58%|12.43|0.83|

At 100 accounts the remaining direct costs are $150 data, $150 AI, $2.625 database storage, $60 video, $13.50 transfer, $0.20 email, $9 monitoring, $450 support, $37.50 compute and a $30 fixed service allowance. Source spend alone is $1.50/account, $0.10/target including lookups or $0.06 for daily monitoring calls alone. A $0.001 increase per call costs $75/month here and $120 at full usage.

Gross break-even is the first ten-account cohort. A hypothetical $6,000 monthly operating budget leaves a $872.83 shortfall at 100. Operating break-even is 120 accounts at the exact mix, or 117 if fractional mix weights are allowed. At constant demand, dividing $6,030 by contribution of $51.57175 per account gives the threshold before rounding up. At zero or negative contribution there is no break-even. The CSV also gives break-even for each tier alone.

## Pressure at full quota

Each row models 100 identical accounts, including $0.30 per account for the shared service floor. The last column gives the maximum annual-plan data acquisition spend per call consistent with 70% gross margin, holding all other assumptions fixed.

|Plan|Monthly / annual USD|Targets / lookups / seats|Calls/account|Monthly GM|Annual GM|Annual data ceiling USD|
|---|---:|---:|---:|---:|---:|---:|
|Starter|29 / 290|5 / 250 / 1|400|71.87%|69.14%|0.001482|
|Pro|89 / 890|20 / 1,000 / 3|1,600|75.42%|72.12%|0.002982|
|Scale|199 / 1,990|60 / 3,000 / 10|4,800|71.04%|66.52%|0.000798|

At $0.002/call, Scale would need roughly $5.77 less direct cost per account per month at annual pricing. Test a smaller discount, fewer bundled lookups or a separate licensed-data pack. Require explicit consent for any paid overages. Enterprise needs a separate quote for rights, volume, support, retention and service commitments. It contributes no assumed revenue.

## Sensitivity at 100 mixed accounts

|Case|Gross margin|Operating break-even accounts|
|---|---:|---:|
|Base|80.11%|120|
|Annual, ten monthly prices paid upfront|77.99%|150|
|All lookup allowances consumed|73.09%|130|
|Full use plus annual|69.57%|170|
|Base at $0.020 per source call|59.02%|160|
|Full use with three source calls per event|65.59%|150|
|Base at five times AI spend|70.74%|140|
|Base at three times support minutes|66.05%|150|
|Base with US domestic Stripe and Billing|81.82%|120|
|Base with Lemon Squeezy international subscription cards|78.11%|120|
|Combined stress|−107.93%|None|

Combined stress uses full annual allowances, three $0.020 calls per event, five times AI, three times support and international Lemon card fees. Processor fees exclude payout costs. A negative `source_limit_usd` means even free data cannot reach 70%. At full monthly utilization the blended ceiling is $0.003649/call. With three calls it falls to $0.001216. Meter pagination, retries and failed requests against an internal spend limit before committing to customer quotas.

## Inputs and accounting

**Public benchmarks checked 2026-12-30.** The [payments register](payments.md) gives card tariffs. [Neon Launch](https://neon.com/pricing) lists $0.35/GB-month for storage. [Supabase Pro](https://supabase.com/pricing) lists $0.09/GB of excess uncached egress after 250 GB. [Amazon SES](https://aws.amazon.com/ses/pricing/) lists $0.10/1,000 outbound emails before attachments. The model charges every unit at these marginal benchmarks for comparability, ignoring allowances. These are independent reference rates. Combining them does not reproduce a vendor invoice.

**Hypothetical inputs.** Assume one licensed call per lookup or daily check at a planning allowance of $0.002. Each event consumes 0.0001 retained GB-month and $0.0005 in compute. Each lookup consumes $0.005 AI and 0.005 GB outbound. Ten percent of lookups trigger one video job at $0.02. Monitoring adds $0.0002/check. Allow eight attachment-free emails per seat and four support minutes per account plus two per seat at $30/hour. Reserve $30/month for shared services and $6,000/month separately for operating costs. These volumes, budgets and the margin hurdle are illustrative. No licensed data, AI, video, monitoring or labor quote is implied.

Annual charges equal ten monthly prices. Spread revenue and one transaction fee over twelve months. ARR equals twelve times normalized MRR. Card rates apply to the assumed tax-free transaction total. Cost of goods sold includes every variable line plus the service floor. Fees remain an expense in this management view. Confirm principal versus agent presentation and revenue recognition with an accountant. Arithmetic uses fractions and rounds each output independently.

The scale rows extrapolate linearly. At 100,000 accounts, support alone implies 15,000 hours/month. Staffing tiers, provider minimums, reliability, storage history, data transfers between services, tax, settlement delays, refunds, discounts, currency conversion, bad debt, acquisition, trial abuse and churn require separate measurements and a cash forecast. For example, every additional $1,000 monthly fixed commitment requires roughly 20 more base accounts. Margin alone cannot establish sustainability.

## Lowest-cost credible starting point

1. For an internal proof, reuse the existing local media and scoring path with synthetic data and simulated payments. No incremental provider purchase is needed. This validates neither hosted demand nor live coverage.
2. For a small hosted pilot, price one isolated Postgres project with backups and authentication, a lightweight API and scheduler, transactional email and local media processing. [Supabase Pro](https://supabase.com/pricing) shows $25/month for a single small project after included compute credits. [Cloudflare Workers](https://developers.cloudflare.com/workers/platform/pricing/) lists a $5 paid floor with 10 million requests and 30 million CPU milliseconds included. This suggests a $30 starting floor before variable costs. Validate runtime compatibility, tenant isolation, regional processing, backup restoration, queue durability, alerting and capacity. The free Workers tier limits CPU to 10 ms per invocation. Do not run video or unbounded polling there.
3. Restrict the first live connector to an approved source and enforce quota before scheduling. [YouTube Data API](https://developers.google.com/youtube/data/determine_quota_cost) lists 100 search calls/day separately from 10,000 units/day for most other endpoints. Even ten full accounts average 250 lookups/day. If each needs a fresh search, default quota is insufficient. Require approved capacity and rights or reduce the offer. Never pool unrelated credentials. Measure actual calls, retention, p95 AI and video cost, support time, conversions and refunds across several renewal cycles before changing price or enabling annual billing.

## Reproduction

From the repository root run `python -B tools/economics.py` for CSV on stdout and `python -B -m unittest discover -s tests -p test_economics.py -v` for deterministic checks. The export contains five exact mixed cohorts and three single-tier portfolios per case. Compare parsed CSV values across systems to ignore line-ending differences. Replace the explicit planning inputs with approved data and rerun both commands before a commercial decision.
