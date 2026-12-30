# V3.1 commercial cost validation

Public rate cards checked 2026-12-30. This is a sensitivity study with synthetic utilization. No account, purchase, access grant, user behavior or realized cost is implied.

**Decision.** Keep $29 / $89 / $199 monthly as test prices. Limit paid enrichment by billable resources, constrain external inference separately from ordinary research and retain the annual discount only as a test. At 100 mixed accounts the typical case clears a provisional 70% gross-margin hurdle. Heavy usage misses it. Converting every permitted research action to a paid model call and returning ten paid posts per lookup produces a loss. The maximum scenario prices a possible extension of the current service. No paid data or inference is switched on.

[Model](../../../tools/economics_v31.py) · [Tests](../../../tests/test_economics_v31.py) · [65 cases](economics.csv) · [Payment qualification](billing.md)

## Results

One paying workspace per account, six Starter, three Pro and one Scale in each ten. Contract MRR is $64 per mixed account before refunds. The table uses monthly billing. Parenthesized figures are annual run rate. Gross margin deducts refunds from sales and charges direct costs against those net sales.

|Accounts|MRR USD (ARR)|Typical gross profit USD|Typical GM|Heavy GM|Maximum GM|Typical X post reads|
|---:|---:|---:|---:|---:|---:|---:|
|100|6,400 (76,800)|5,247.02|83.66%|62.86%|−33.75%|30,000|
|1,000|64,000 (768,000)|52,740.21|84.09%|63.30%|−33.31%|300,000|
|10,000|640,000 (7,680,000)|527,672.11|84.13%|63.34%|−33.26%|3,000,000|
|100,000|6,400,000 (76,800,000)|5,276,991.07|84.14%|63.34%|−33.26%|30,000,000|

**Capacity boundary.** X pay-per-use caps Post reads at three million per monthly billing cycle. The typical 10,000 row is exactly at that limit. Larger typical portfolios, heavy portfolios at 10,000 and above, and maximum portfolios at 1,000 and above require an enterprise agreement or reduced coverage. Every CSV row flagged `post_cap_exceeded=True` is a theoretical extrapolation. Actual achievable margin beyond that limit is unknown. At 100,000 accounts even a perfectly equal allocation allows only 30 paid posts per account each month under one standard allowance.

At 100 accounts modeled net sales are $6,272 typical, $6,208 heavy and $6,080 maximum. Typical direct costs include $370 processing, $150 data, $11.75 AI, $0.47 media, $0.25 retries, $450 support and $42.51 combined database storage, compute, bandwidth, email and shared services, rounded independently. The remaining $5,247 gross profit falls short of the [earlier hypothetical $6,000 operating budget](../v3/economics/README.md). At constant typical contribution and exact mix, 120 accounts would cover that budget. Payroll growth, acquisition, tax, insurance, currency costs, reserves, churn and settlement timing require a separate cash forecast.

## Price floors and limits

For 100 accounts all on the named tier, the following is the smallest monthly sticker price that reaches 70% GM given the workload. The annual column uses ten times the sticker price collected once per year. These are required prices under assumptions, without evidence of willingness to pay.

|Tier|Test price|Typical minimum|Heavy minimum|Heavy annual sticker minimum|Maximum minimum|Heavy post budget per account|
|---|---:|---:|---:|---:|---:|---:|
|Starter|29|17.94|38.42|43.82|122.35|183|
|Pro|89|33.49|103.24|121.60|438.29|1,863|
|Scale|199|80.89|283.67|338.13|1,275.38|3,568|

- Heavy loads justify testing separate monthly X allowances of at most 180 / 1,800 / 3,500 posts at current monthly prices, subject to the lower provider-wide ceiling. Admission must reserve resources for a whole response before work starts. A priced lookup can return multiple billable objects. Count post and user expansions separately.
- A daily check costs $0.15 per monitor per 30 days at one new X post per check, $0.45 at three and $1.50 at ten. This covers post reads only. Daily scans share the lookup meter with discovery. At full target counts, 150 / 600 / 1,800 checks leave 100 / 400 / 1,200 other lookups. Typical use assumes fewer scans than the full daily schedule.
- [Service limits](../../../saas/services.py) permit 1,000 / 5,000 / 10,000 retained rows and 30 / 90 / 180 days. At one row per monitor per day, Scale needs 10,800 rows to preserve all 60 monitors for 180 days. At most 55 fit with no other rows. Restrict retention or expand storage after measurement. Imported observations and multi-item pages further reduce capacity.
- At 100 mixed heavy users even free inference alone cannot attain the hurdle. At 100 mixed users consuming all quotas but one paid post per lookup, deterministic research and local media, the capped case yields 80.11% GM. With everything else held constant, its headroom funds 2,776 additional model calls per average account. Do not spend the same headroom twice. The CSV AI and post ceilings are alternatives. An infeasible ceiling means removing that expense alone is insufficient.

The minimum normalized gross price equals all nonpercentage costs divided by ((1 − refund share) × (1 − 0.70) − processing percentage). Include the fixed charge per transaction amortized over its billing interval, allocate the $30 service floor, and round up to the next cent. For annual sticker prices multiply normalized revenue by 12/10. The tests check both sufficiency and failure one cent below the calculated lower bound.

## Public benchmarks

|Input|Official basis|Scope|
|---|---|---|
|Data|[X pay-per-use](https://docs.x.com/x-api/getting-started/pricing) $0.005 per Post read or $5/1,000. User reads cost $0.010 each.|Assume posts alone. Repeat reads within a UTC day can be deduplicated as a soft guarantee. Billable outputs, data rights, availability and feature coverage must be validated independently.|
|Inference|[GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini) $0.75 per million input tokens and $4.50 per million output tokens.|Assume 1,400 uncached input and 250 output tokens per job, $0.002175 before retries. No premium tools or residency uplift.|
|Media and workers|[AWS Lambda pricing example](https://aws.amazon.com/lambda/pricing/) $0.0000166667/GB-second and $0.20 per million requests.|Assume 2 GB for 20 seconds per media job, 0.25 GB for 250 ms per ordinary operation. Measure actual CPU, memory and temporary storage before selecting a host.|
|Database|[Neon Launch](https://neon.com/pricing) $0.106 per CU-hour and $0.35 per GB-month.|Assume 100 ms CU per operation and 100 KB per retained row at full storage. Ignores idle minimums and history.|
|Transfer and email|[Supabase overage](https://supabase.com/pricing) $0.09/GB uncached and [SES](https://aws.amazon.com/ses/pricing/) $0.10 per thousand outbound emails.|50 KB per operation, 10 MB additional per media job and eight messages per seat plus report count. Independent marginal rates ignore bundled usage.|
|Payments|[Paddle](https://www.paddle.com/pricing) 5% + $0.50. [Stripe US](https://stripe.com/pricing) domestic cards plus subscription Billing 3.6% + $0.30.|One successful subscription charge per term. Keep fees on refunded volume conservatively. At 100 typical accounts, the US sensitivity gives 85.41% GM. Neither route is an eligibility conclusion.|

## Demand assumptions and sensitivity

|Case|Lookup utilization|Research utilization|Posts per lookup|AI share of research|Media share of lookups|Retries|Refunds|Support factor|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Typical|40%|2%|1|25%|1%|2%|2%|1×|
|Heavy|85%|25%|3|40%|5%|8%|3%|1.5×|
|Maximum|100%|100%|10|100%|10%|20%|5%|2.5×|
|Capped|100%|100%|1|0%|0%|5%|2%|1×|

Assume 30 days per period, all seats active, full storage and all report allowances. Research caps are 100 / 500 / 1,500 per day. API, MCP and export operations also consume research and are counted once. Retries repeat compute, transfer, media and inference, with identical X resources within a UTC day. A retried page with ten new posts adds $0.05. Support starts at four minutes per account plus two per seat at an assumed $30/hour. The $30 fixed operating infrastructure allowance is a planning input. Reconcile against invoices before using it for capacity commitments.

Holding all other typical inputs constant at 100 customers, moving to ten posts per lookup cuts GM to 62.13%, doubling support lowers it to 76.48%, refunding 10% lowers it to 82.21%, increasing retries to 20% lowers it to 83.62% and using AI for every research operation lowers it to 83.08%. Under ten-month annual pricing, mixed heavy GM falls to 57.35%.

Run `python -B -m tools.economics_v31` for CSV and `python -B -m unittest discover -s tests -p test_economics_v31.py -v` for the five deterministic tests. Outputs include exact-cohort counts, normalized annual fees, itemized costs, alternative ceilings, scale limits and pricing floors. No demand forecast, live quota allocation or merchant enrollment follows.
