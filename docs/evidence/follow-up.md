# Post-migration verification

[Migration](https://github.com/TheHalfmoon/Flowstack/pull/1) · [Profile controls](https://github.com/TheHalfmoon/Flowstack/pull/2) · [Replay and capacity](https://github.com/TheHalfmoon/Flowstack/pull/3) · [Research and delivery](https://github.com/TheHalfmoon/Flowstack/pull/4) · [Hosted results](https://github.com/TheHalfmoon/Flowstack/actions)

Review the changes in order. After merging a predecessor, retarget its successor to main and verify the resulting tree. The platform jobs run on branch pushes and on main. Same-repository engineering PR events skip the duplicate job. No signed release has been approved.

## New work against the original register

|Components|Implemented behavior|Reproducible check|
|---|---|---|
|P005–008, P015, P026–027, P050, P070, P077|Local setup, restored drafts, guides, handle and domain preview, copy fallback, memory removal and local diagnostics|tests/test_controls.py and tests/support_journey.py|
|P014, P018–022, P028, P032|Dated source account, nullable lift, exact threshold, separate carousel likes, rank by account breadth, disjoint windows and exact offer|tests/test_research_filters.py and tests/browser_smoke.py|
|P025, P071, P083|Weekly totals in Markdown and HTML, review within watch scope and persistent slide direction|tests/test_records.py and tests/desk_smoke.py|
|P035, P037, P044, P045|Source ranges, complete templates, replies separate from quotes and explicitly estimated intent|tests/test_research_filters.py and tests/clients.py|
|P079–082|Inclusive date reset, canceled search, unavailable source and duplicate write suppression|tests/browser_smoke.py, tests/support_journey.py and tests/test_controls.py|
|FS02 and FS09|Chronological SQL replay with a fallback, dense peer reuse and lightweight comparison|tests/test_ledger.py and the Million-row qualification workflow|
|FS07 and FS11|Real installed macOS window check in a fresh profile|tests/installed_mac.py and Verify Flowstack|

This table describes changes awaiting independent hosted acceptance. It does not rescore [the historical register](matrix/qualification.csv). In particular, no live labels, ad account access, signed installers, remote publishing or diagnostic uploads were added. No dataset or private founder installation is required for automated synthetic tests.

## How to reproduce

From a clean checkout, run the commands in [Verify Flowstack](../../.github/workflows/verify.yml) with Python 3.13. Use the pinned test dependencies in tests/requirements-ci.txt for the client and browser jobs. For a smaller offline check, run the following from the repository root.

```sh
python -B tools/check_public.py
python -B -m unittest discover -s tests -v
python -B -m unittest discover -s tests/founder_eval -v
```

While GitHub reported [runner delays](https://stspg.io/8nth7qgx66br), a no-file check read the GitHub archive in memory and reconciled file hashes with the Git tree. A subset of tests used named in-memory SQLite databases in place of disposable files. It included the scenario, creative, record, profile and research suites plus engine and ledger checks excluding HTTP, process and concurrent writer cases. The dispatcher check used the client fixture arguments, a synthetic sidecar and explicit write permission in an isolated workspace. No transport, installed app, native build or timing result is inferred from these checks.

The date test expects P1-10, P3-10 and P1-09 after selecting Reels from December 27 to 29, 2026. The temporal cache test adds a previous day's data between two decisions. It verifies the precise ID lists and independently expected medians. See [the public dataset check](../../.github/workflows/historical.yml) for the pinned-source comparison. Its output is aggregate evidence only.

A hosted result must identify the commit, run and applicable artifact hash. Inspect the scale summary and compare output digests across five repetitions before reporting performance. Archive retention is one day. Preserve only sanitized measurements in Git.
