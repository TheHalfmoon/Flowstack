# US YouTube chart archive and evaluation

**Decision**  A real public archive can be refreshed on request and queried locally. Accuracy on current social posts remains INCONCLUSIVE. The available chart labels measure retention of selected videos. No actual target-platform account was accessed. The source is historical even when the local cache is fresh.

## Source and processing boundary

[Dataset version 115](https://www.kaggle.com/datasets/datasnaek/youtube-new/versions/115) by Mitchell J, hosted by Kaggle. The [official metadata](https://www.kaggle.com/api/v1/datasets/view/datasnaek/youtube-new) reported version 115 and CC0 Public Domain at retrieval. [CC0](https://creativecommons.org/publicdomain/zero/1.0/) applies to the dataset as supplied. [Kaggle terms](https://www.kaggle.com/terms) govern access. No video, audio, thumbnails or copyrighted text are included in the release. Access used a public download without account credentials or payment. Local disk, CPU and bandwidth remain necessary.

[connectors.py](../../../../connectors.py) uses one fixed dataset URL. Redirects are restricted to HTTPS on the Kaggle API or Google Storage host. It validates a single CSV member, size and pinned SHA-256. It checks the parsed column count and retained fields. The original descriptive text contains nonstandard quoting. A strict RFC reader failed, so the adapter uses Python's normal CSV dialect for this exact file, checks all fields used and drops the prose. The cache stores video ID, channel label, UTC publication time, chart date and views. No secrets or workspace data enter requests. It never reads a URL supplied by an imported row.

The only network action is an explicit approved refresh. The API request uses a 25 s socket timeout, no automatic retries and a minimum 60 s interval. A 429 response defers attempts for at least an hour or longer according to the numeric Retry-After delay. A missing or nonnumeric value sets a 24-hour pause. Rates are client limits, with no guarantee of service. Invalid or unavailable responses retain the preceding snapshot with a stale warning. Refresh is required after 24 hours for evaluation. An operator can explicitly allow stale output for historical browsing. Delete removes the private cache file and leaves a data-free status marker. That marker also blocks loading a stale data file copied back by itself. Keep this cache out of restores. Delete any separate copies and backups under the operator's control when withdrawing data. The connector stays isolated from user workspaces.

## Reproduction

Run from the Flowstack V2 root. Cache paths must be operator-controlled. These commands work with Python's standard library. Use a new output directory per evaluation. Delete is a separate explicit action.

```
python -B connectors.py refresh --cache scratch/measure/cache --approve
python -B connectors.py status --cache scratch/measure/cache
python -B connectors.py leaders --cache scratch/measure/cache --limit 10
python -B tests/founder_eval/adapter.py chart --cache scratch/measure/cache --output scratch/measure/replay
python -B tests/founder_eval/adapter.py synthetic --output scratch/measure/seeded
python -B tests/founder_eval/evaluate.py docs/flowstack/v2/providers/chart/labels.csv docs/flowstack/v2/providers/chart/candidate.csv
python -B -m unittest discover -s tests/founder_eval -v
python -B -m unittest discover -s tests -p test_connectors.py -v
python -B connectors.py delete --cache scratch/measure/cache --approve
```

Seven provider tests cover consent, cooldown, expiry, timeout, recovery, 429 backoff, cache tampering, deletion, redirects, record conflicts and explicit offline export. The supplied evaluator's seven tests and five adapter tests passed. Failure scenarios use a controlled transport. Refresh and the local leaderboard were also exercised against the real archive on Windows 11 and Python 3.14.7. Ubuntu on WSL2 with Python 3.14.4 passed the same tests. Its offline replay produced identical case files, predictions, exclusions, hashes and confusion counts for both cohorts. This is a repeat on one host. The fifth adapter test independently reruns the supplied evaluator against the published tables without a download.

## Search the real archive offline

Before deleting a fresh cache, export the next-day subset to a new JSON file. Import it only into a new dedicated database. **Legacy import replaces the selected collection.** The example assumes the cache path above and fresh destination paths.

```
python -B connectors.py export --cache scratch/measure/cache --output scratch/measure/chart-profile.json --approve
python -B cli.py --db scratch/measure/chart.db ingest scratch/measure/chart-profile.json --approve
python -B app.py --db scratch/measure/chart.db --open
```

The Windows import accepted 2,839 distinct video IDs with no rejects. Searching for the channel NBC News returned a leading record with 1,469,703 views and four baseline peers. The report source points to the pinned dataset. Find the matching video ID in USvideos.csv. The account and brand fields both use the original channel label. The date is the publication day in UTC. The annotation shows the actual calendar date of the chart snapshot. The opening was unavailable. Ignore any automatically inferred creative labels, brand fit, hook taxonomy or format recommendations from this subset. There is no exact observation timestamp. Use this legacy profile for channel search, date, count and relative comparison only. The exported file and database are operator-owned copies outside the provider cache. Remove them and their backups separately on withdrawal. Neither copy is distributed in the source package.

## Frozen comparison

The [product freeze](../evaluation-freeze.md) and [prospective proxy definition](cohort-freeze.md) were recorded before retrieving chart rows. The second document had SHA-256 `b84e749ea1b9ed04e6ef9ba0dc649311c652756de724f47dcfa759cddecd4824` at that point. No parameters were tuned after retrieval. Both runs passed the predictions from engine.enrich to the supplied exact-ID evaluator with all eligible negatives. A separate rational reference checks the candidate threshold against the cited peer days.

The 40,949 downloaded rows yielded 40,898 distinct video-date measurements after collapsing 49 duplicate rows and excluding both members of one conflict. The file covered 205 chart dates from 14 November 2017 through 14 June 2018. Of 6,351 distinct videos, 3,512 lacked a next-calendar-day chart measurement. 2,271 measured videos were in development. Starting 13 March 2018, 210 lacked sufficient historical days and another 30 lacked a complete future comparison chart. All 328 remaining videos were evaluated. A positive meant presence on the chart three days after measurement. The [exclusion ledger](chart/exclusions.csv) records all excluded non-development IDs. SHA-256-derived case IDs are pseudonyms.

|Cohort and rule|TP|TN|FP|FN|Precision|Recall|False positive rate|2 FP + FN|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Historical retention, median of 12 prior days at most|54|77|10|187|84.38%|22.41%|11.49%|207|
|Historical retention, previous eligible day|42|80|7|199|85.71%|17.43%|8.05%|213|
|Seeded V1, median of 12 prior days at most|24|175|0|1|100%|96%|0%|1|
|Seeded V1, previous eligible day|22|175|0|3|100%|88%|0%|3|

The archive has 241 positives and only 87 negatives. The latter falls short of the 100-negative requirement. Recall and false positive rate also miss the stated targets. As chart membership is selective and observation times are missing, this comparison cannot establish actual spike accuracy. Seeded regression uses the original held-out day and its 25 planted positives. Its single candidate miss is EX-72-24. The bundled sample contributes no evidence.

[Historical run, errors and file hashes](chart/result.json) · [Synthetic run, errors and file hashes](synthetic/result.json)

## Timestamped cohort adapter

A genuine annotated post cohort still needs independent labels. Supply a versioned Flowstack observations JSON for one platform and non-ad kind, exactly as known at each decision. Filter later backfills before evaluation. The adapter selects the earliest event in the 24–48 h window and uses ledger.project. Generate the eligible case inventory and predictions offline. Independent reviewers should annotate without seeing predictions. Use precisely the eligible observation reference IDs in the evaluator's case_id,label CSV. A mismatch invalidates the run.

```
python -B tests/founder_eval/adapter.py posts --observations authorized.json --output unlabeled
python -B tests/founder_eval/adapter.py posts --observations authorized.json --labels adjudicated.csv --output scored
```

A qualifying score still requires review of time cutoffs, label provenance, consent, sampling and independence. No current Meta, Google Ads, TikTok, live YouTube, Instagram or other hosted connector is qualified by this dataset.
