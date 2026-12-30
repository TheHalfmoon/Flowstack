# Hosted historical comparisons

**Decision on 2026-12-30.** Retain the existing Python path. A single workspace-scoped query into SQLite's native engine is worth testing on the hosted database for lower round-trip counts. The isolated comparison gives no basis for cutting infrastructure spend or changing production behavior.

[Benchmark](../../../tools/hosted_benchmark.py) · [Hosted rule](../../../saas/jobs.py) · [Planning inputs](economics/README.md) · [Existing native experiments](../../../native/METRICS.md)

## Workload and reproducibility

Run from the repository root using only the Python standard library.

```sh
python -B tools/hosted_benchmark.py --accounts 10 100 1000 --days 14 --trials 10 --monthly-runs 30 --usd-per-cpu-hour 0.10
python -B tools/hosted_benchmark.py --accounts 10000 --days 5 --trials 5
```

The second command is an unmeasured larger pressure test. The script refuses inputs exceeding one million potential daily points. It writes a JSON report to stdout, keeps the database and SQLite temporary data in memory and has no network, account, delivery or model dependencies. Omit the optional price to report only CPU hours. No vendor rate is implied.

[The source snapshot](https://github.com/TheHalfmoon/Flowstack/tree/a41e9cd6a0230644dd4bf72771f3d1c0420d2825) defines the hosted briefing's latest-scan and two-day comparison. The benchmark uses the plan mix and full monitor limits from `tools.economics`, with one briefing per workspace per run. It tests the historical projection only. It excludes access checks, Django object construction, target names and URLs, rendering, queueing, network I/O, writes and delivery. All records are synthetic.

- The baseline translates the branching and per-monitor reads from `saas.jobs.delta` into Python and indexed SQLite queries. The optional projection uses one indexed statement per workspace. Both use a fixed clock, deterministic monitor order and the same in-memory schema. Workspace-local identifiers deliberately collide across tenants.
- Latest scan means highest sequence number. An empty, failed, absent or stale latest scan suppresses comparison even if an earlier run was successful. An age of interval plus six hours is accepted. Snapshots expiring exactly at the clock are excluded. The newest two valid dates must be consecutive. Missing outcomes retain the monitor identifier and no facts.
- Twelve cases include missing history, expiry at the boundary, a valid older pair, skipped dates, identical counts and a large negative change. Before timing, the script compares each full tuple, verifies expected availability, checks workspace references and delta values and traces SQL statement counts. Every timed and sustained run must reproduce the baseline SHA-256 over ordered workspace, monitor, day, reference, value, change and acquisition data.
- Timings include indexed reads, conversion to tuples, JSON encoding and hashing. Fixture construction and query tracing occur outside the timer. The two methods alternate first position over ten warm trials. Nearest-rank p95 equals the slowest trial here. A separate run of at least half a second per method samples process CPU. The report includes raw timings, throughput, setup time, CPU sample counts and process lifetime peak resident bytes using `native.bench.peak_rss`. The shared high-water mark cannot establish memory savings by method.

## Preliminary in-memory observations

One shared development environment with Python 3.14.7 and SQLite 3.50.4, 14 possible daily snapshots per monitor. These are local synthetic measurements. A hosted runner, production database and concurrency test remain outstanding.

|Workspaces|Monitors|Points|Eligible|Queries Python / SQL|Python p50 / p95 ms|SQL p50 / p95 ms|CPU ms per run Python / SQL|
|---:|---:|---:|---:|---:|---:|---:|---:|
|10|150|1,918|48|259 / 10|1.53 / 2.35|1.11 / 1.76|1.76 / 0.89|
|100|1,500|19,264|500|2,596 / 100|10.06 / 13.50|7.98 / 9.68|11.63 / 12.34|
|1,000|15,000|192,514|5,000|25,996 / 1,000|186.61 / 212.72|127.07 / 151.92|192.71 / 144.53|

|Workspaces|Expected output SHA-256|
|---:|---|
|10|`b37eda97166d6d9bd8a3b5f8b9550be8bd56c508fc5d09cf41019f58c2d05aff`|
|100|`ad48b5eea19b22357d9f34fcabfa6faed77234eea17bfb982f20758194003104`|
|1,000|`5ee72152cea931c97a6de140fde6f38ab483756bdcc4a6ceb7f2ffca158afec2`|

At 1,000 workspaces the SQL path reduced p95 by about 28.6% in this sample. CPU estimates at this scale had only three and four sustained iterations respectively. At 100 workspaces SQL used slightly more CPU despite lower wall time. Repeat the experiment under controlled load before drawing conclusions about either difference.

## Commercial interpretation

Compute the monthly CPU-hour difference as (Python process seconds minus SQL process seconds) × runs per month ÷ 3,600. A negative result indicates more CPU consumed by SQL. At 1,000 workspaces, 30 runs and a hypothetical $0.10 per CPU-hour, the difference was about 0.000401 CPU-hours or $0.000040 per month. Actual bill reduction is unknown and could be zero on provisioned capacity. Database CPU can shift to another meter on a separate host. More reports per workspace, I/O billing, query plans, caches, provisioning steps and concurrent writers require measurement. Keep provider calls, media, inference and storage budgets separate.

## Qualification boundary

The [V2 media study](../v2/performance/README.md) retained Python when the frame kernels missed the two-workload latency gate. Existing [daily kernels](../../../native/metrics.py) compare publication cohorts at a fixed observation age. Applying those kernels directly to rolling pageview snapshots would change the statistic. The present experiment uses native database execution for the new workload and preserves those independent C, C++ and Rust implementations and their differential suite. No newly compiled backend or GPU result is claimed.

Before adopting a production variant, differential-test actual authorized Django queries and complete rendered briefings on Postgres against a frozen clock. Include tenant isolation, simultaneous corrections, expiry during transactions, cancellation and delayed jobs. Record query plans, process and database CPU, memory per worker, tail latency, retries and invoiced utilization. Require exact output equivalence and repeatable improvements in the complete workflow before considering a rollout.
