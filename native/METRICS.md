# Daily scoring experiment

FS09 tests three optional implementations against the unchanged Python ledger. Keep Python as the product runtime. No route, package, provider, account or user profile is changed by this experiment. Only generated observations are used.

## Runner commands

Use the same Git revision, runner type and Python version for comparison. The examples use a standard hosted Linux shell. On Windows pass the corresponding runner temporary directory and use the same scripts. The existing build command now also produces daily_c, daily_cpp and daily_rust shared libraries in the selected scratch directory.

```sh
python -B -m unittest discover -s tests -p test_native_metrics.py -v
python -B native/build.py "$RUNNER_TEMP/libs"
python -B native/bench.py "$RUNNER_TEMP/libs" "$RUNNER_TEMP/kernel.json"
python -B native/metrics.py --libs "$RUNNER_TEMP/libs" --scratch "$RUNNER_TEMP/metrics" --output "$RUNNER_TEMP/daily.json" --sizes 1000 10000 100000 --trials 5
```

Use the dedicated standard hosted capacity job with sufficient free disk and time for the million-row command. Run it serially alongside the full workspace profile. Avoid overlapping performance jobs.

```sh
python -B native/metrics.py --libs "$RUNNER_TEMP/libs" --scratch "$RUNNER_TEMP/metrics" --output "$RUNNER_TEMP/daily-million.json" --sizes 1000000 --trials 5
```

Keep only the result JSON in the short-lived engineering artifacts. The script uses Python's standard library, SQLite and three local compilers via build.py. No model, user database or online service is required. Always supply a trusted build directory.

## Contract

The group key represents one platform, brand, account, kind and elapsed-day cohort. The caller supplies an entire group within a batch. Records are ordered by group, UTC publication-day ordinal and view count. Each item contributes exactly once at 24 hours. This ordering makes prior days complete at each decision. Backfills, unequal observation ages, changing cohort membership, and incomplete historical evidence still require chronological Python replay.

The C ABI is `int fs_daily(const Point *rows, size_t count, uint64_t *output)`. Point consists of two unsigned 32-bit fields for group and day followed by one unsigned 64-bit view count. The natural record size is 16 bytes. Day must be within 1 through 3652059, views within 0 through 2^53 − 1. Both arrays must be valid, initialized, aligned, disjoint and readable for count elements. Output must also be writable and exclusively borrowed. The caller owns both allocations. No pointer survives return. Zero-length input succeeds even with null pointers.

The return code is 0 on success, 1 for invalid values, 2 for unsorted input and 3 for invalid buffer arguments. Checked failures precede all output writes. The Python wrapper rejects integers that would wrap in the ABI. The scorer uses the previous 12 distinct publication days and requires three. It computes each day's doubled median and their doubled median, giving the exact baseline in quarter views. Each output word is four times that quarter-unit number plus a status in the low two bits. Status 0 means sparse, 1 means zero baseline, 2 means below threshold and 3 means a spike. The comparison is four times views against three times the quarter-unit baseline. All intermediates fit unsigned 64-bit arithmetic.

## Evidence and interpretation

The unit suite checks integer arithmetic against independent rational medians. On a compiled runner the script compares all three native variants with the Python implementation across 519 sets of daily records, including ties, zero medians, sparse days, dense cohorts, window eviction, a half-view edge and the exact count ceiling. It exercises 12 malformed batches at the adapter or kernel boundary. It also extends the frame tests with 328 extra byte pairs and unequal lengths. UTF-8 and malformed bytes exercise the buffer contract only.

For each scale the harness generates 50 posts per account across 25 days. It ingests 10,000-row batches through ledger.ingest and cross-checks up to 1,000 ordered IDs and metric values against ledger.project. The fixture is intentionally ordered by insertion. It is unsuitable for timing a general unsorted import. The setup duration includes validation and these oracle checks and is reported separately.

Each timed job starts a new process, loads its backend, opens the synthetic SQLite file read-only, scans every record, decodes JSON and extracts columns, scores batches and computes an ordered digest of every observation ID and packed result. Scoring time includes native argument conversion, transfer and result unpacking. Every run must agree with the Python output digest, row count and planted spike count. Job order rotates by trial. The OS disk cache remains warm. Cold time ends at the open connection. Peak memory is process high-water RSS. The nearest-rank p95 equals the slowest sample for five trials.

This workload measures end-to-end scoring from stored observations through a checked numerical result. The separate tests/benchmark_v2.py workload remains mandatory for preview, approved ingestion, full evidence response and recovery-related overhead. Compare both on the same revision. Hold adoption until target systems reproduce exact behavior, sustained end-to-end p95 improvement of at least 20 percent and acceptable memory use. No timing or parity pass is implied by the presence of a library. Omit the benchmark command to leave all production processing on its existing Python path.
