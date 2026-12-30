# Next-day attention in public encyclopedias

[Protocol frozen in 1f2f0c7](https://github.com/TheHalfmoon/Flowstack/blob/1f2f0c79dcde2dc64e4b47b0bdbea0e38b169f30/docs/evidence/attention-freeze.md) · [Counts, timestamps and hashes](attention.json) · [Source terms](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/documentation/access-policy.html#data-licensing)

The four English and four Arabic Wikipedia article series returned 11,696 daily observations. All eight had complete calendars. The decision horizon ends 2025-12-31. This evidence is historical. Use `python -B tests/attention.py --approve` to request the eight public series. Compare the hashes before treating a second extraction as replication.

|Project|Decisions|TP|TN|FP|FN|Precision|Recall|Cost vs simple|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|English|1,756|2|1,746|1|7|66.7%|22.2%|9 vs 8|
|Arabic|1,756|0|1,755|1|0|0%|Undefined|2 vs 2|

Neither cohort met the minimum 30 positives. The Arabic holdout contained no day meeting the fixed next-day threshold, so recall has no denominator. The English detector missed seven of nine high-attention days and cost one unit more than the simple rule. Keep the fixed cutoffs and avoid claiming generalization. This cannot qualify social posts, recognition, ads or provider freshness.
