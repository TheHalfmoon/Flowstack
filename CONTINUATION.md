# Continue engineering

Use the head of [PR #6](https://github.com/TheHalfmoon/Flowstack/pull/6) and its current checks. Read [V3.1 evidence](docs/flowstack/v31/qualification.md), [open dependencies](docs/flowstack/v31/activation.md), [component register](docs/flowstack/v31/components.csv) and [journeys](docs/flowstack/v31/acceptance.csv) first. Preserve #2 → #3 → #4 → #5 → #6. Recheck integration and independent approval on each exact head. Existing holds remain.

The account service uses IDNA before assigning a trial. Special-use .invalid domains are only available to isolated tests. Run the full hosted workflow for the concurrent trial case and two-session access checks in both languages. Inspect the current macOS 15 and 26 jobs separately. An installed macOS 26 pass on ad1f9b32 does not qualify a later revision.

## Earlier V3 record

Resume from work/saas at the top of the existing dependency chain. The [commercial test revision](https://github.com/TheHalfmoon/Flowstack/tree/e6ebdf5f6524c0a8d96c595b9e822d8d2701f277) and [assessment](docs/flowstack/v3/qualification.md) describe engineering evidence. Run the [hosted job](.github/workflows/saas.yml) through the pull request, avoiding duplicate submissions. Check the actual revision and runner results before integrating main ← engineering/support ← engineering/capacity ← engineering/research ← work/continuous ← work/saas. No external services should be enabled by checkout or by the test suite.

1. Compare the new test output to the [customer journey register](docs/flowstack/v3/acceptance.csv) and [local component register](docs/evidence/matrix/current.csv). Update each only for observed behavior. Regenerate the [interactive board](docs/flowstack/v3/dashboard/index.html) with python -B docs/flowstack/v3/dashboard/sync.py --write after reviewing the CSV.
2. Inspect the strict runner result, then the separate PostgreSQL restore exercise in the same job. A skipped required method fails hosted qualification. Confirm that the source database and the restored database were distinct. Prioritize the [product findings](docs/flowstack/v3/qualification.md), PostgreSQL races, real browser widths and a restored backup on an isolated host. Check Mailpit, inactive account transitions, operator permissions, external consent expiry, task age and duplicate delivery under worker loss.
3. Use the [sandbox protocol](docs/flowstack/v3/sandbox.md) with test-only secrets supplied privately to an authorized environment. Keep enterprise terms and annual pricing provisional. Require dated commercial rights for social and advertising data and real licensed evaluation cohorts before enabling a source.
4. Qualify each named assistant over private TLS with a registered callback and actual revocation. Keep the [release hold](STATUS.md) until measured gates pass and public launch is separately approved.

## Earlier local engineering record

Read [current status](STATUS.md), [83 findings](docs/evidence/matrix/current.csv), [execution details](docs/evidence/continuous.md) and [external dependencies](docs/evidence/external.md). The prior V2 evidence source is [0e4deb4f2](https://github.com/TheHalfmoon/Flowstack/tree/0e4deb4f2000032ceadadd405293f66a7ae6b158). Documentation and qualification instrumentation follow that implementation. No local checkout or operator data is required to resume.

1. Inspect [PR 2](https://github.com/TheHalfmoon/Flowstack/pull/2), [PR 3](https://github.com/TheHalfmoon/Flowstack/pull/3), [PR 4](https://github.com/TheHalfmoon/Flowstack/pull/4) and the successor from work/continuous. Use the head and merge SHA of each run. Await successful required checks and reviews before integrating in order. Revalidate after each base change. Preserve history without force pushes.
2. Inspect the hosted platform, acceptance, historical replay and two distinct scale experiments already requested. Preserve the small aggregate results and hashes before the one-day artifacts expire. Never interpret historical or uncompiled cases as performance of the current native implementation. Avoid duplicate dispatches.
3. Reproduce the component gate with python -B tools/check_public.py. Run python -B -m unittest discover -s tests -v, the founder evaluator suite, then the dedicated SDK, CLI, browser, FFmpeg and installed workflows. Verify the full merged public archive against the final commit. Keep browser and hardware evidence separate from in-process results.
4. Review provisional benchmark adoption and output limits with measured peak process bytes, exact result hashes and full path p95. Exercise cancellation, RTL, native file open/save, concurrent caps at two and five hundred, data retention and authorized restore across the installed clients.
5. Keep the local-only work separate from authenticated services. Preserve the original evaluation rules for real social outcomes and ASR. Use only approved independent labels. The public attention series did not meet the positive-count minimum. No release, commercial activation, message, posting or payment is authorized.

## Prior work

Start with the head of work/continuous. Preserve the chain main ← engineering/support ← engineering/capacity ← engineering/research. Inspect existing jobs before requesting another. Use the pinned [public series design](docs/evidence/attention-freeze.md) and keep independent task branches separate until their changes are reviewed and tested together. Record the working tree and all open requirements against the historical 83-component baseline.

## Earlier verification instructions

1. Check the latest GitHub Actions run for the current branch and the [83-component register](docs/evidence/matrix/qualification.csv). Preserve the historical snapshot. Record any new component decisions in the next release evidence.
2. On a remote branch, run the Python suites and the actual client checks in the CI workflow. Keep public runner inputs synthetic or independently licensed. Verify fresh checkout, application startup, installed behavior and all cited IDs.
3. Prioritize unresolved local research and export features in FS10. Supply an independent acceptance test and a precise result for each change. The original Deep REA dashboard remains a historical snapshot.
4. For real spike evaluation use the [frozen criteria](docs/flowstack/v2/evaluation-freeze.md) and [evaluation adapter](docs/flowstack/v2/providers/README.md). Obtain independently adjudicated labels for an unseen cohort with time-stamped observations before evaluating. Do not publish private input or derived user reports.
5. Validate native desktop behavior on actual targets and try a larger controlled benchmark only on free remote capacity. Record package digests and dependencies. Never mark an external dependency accepted solely on the strength of a fixture.

No operator database or previous conversation is needed to build and test the offline core. An approved Postral executable is needed only to repeat the separate optional interoperability exercise. [Remote policy](AGENTS.md) governs all future work.

Verify tests/support_journey.py on a clean runner. Check both directions, denied clipboard access, local-only preview, removal cancellation, diagnostics opt-out and draft recovery. The earlier 83-row matrix is a historical snapshot. Add subsequent decisions with commit and run IDs.

If a standard hosted runner is unavailable, check the Checkout and profile checks workflow or trigger its workflow_dispatch job. It covers the offline suite. The platform and browser tests still require the Verify Flowstack workflow.

Retest support controls and sprint downloads after every privacy change. On narrow screens use the top Help button. Review a resumed and renamed draft, cancel removal twice, and check the workspace identity after final removal.

Review the Million-row qualification log and short-lived million.json artifact. Preserve sanitized p50, p95, peak memory, DB size and input and output sizes with the tested SHA. Verify the full ordered endpoint result on the standard 100k job as well. Large comparison responses still include evidence IDs twice by contract. A large speedup without matching evidence is a failed result.

Check source dates and account IDs with compare_competitors, filter market by exact offer, and compare history windows with a niche or format. The default market metric is views. For metric=likes inspect metric_value, metric_baseline, metric_lift and metric_peers. Original views lift and outlier remain unchanged. Keep unknown and partially observed dates separate and disclose that publication counts reflect only the loaded source.

Use tests/browser_smoke.py to verify a delayed search on the actual page. After Cancel, the previous list must survive the late success. Confirm retry on service failure, zero matches, the inclusive date filter and exact reset of initial ordering. Compare both languages and the narrow layout. A passing isolated JavaScript check is insufficient evidence for browser or native compatibility.

Run the desk browser smoke test for the new report scope and saved reading direction. Check an English interface exporting an RTL deck, an escaped hook and one selected brand. A filtered report narrows the current briefing and counts. It does not recalculate recommendations for an unselected brand.

Review the newest Verify Flowstack push, not a duplicate same-repository PR event skipped by design. Check macOS launch and shutdown, codesign verification and the receipt replay after a simulated network loss. The macOS --verify-window entry point requires FLOWSTACK_WINDOW_TEST_ROOT to name a new absolute directory. Run tests/installed_mac.py against the app for automatic cleanup. Keep every commercial signing and distribution step separate.

Review [the branch sequence and evidence](docs/evidence/follow-up.md). Retest all 72 operations, including save_template and fill_template, through real transports. Launch the bilingual studio and confirm clipping, reading order and file content. Note any observed differences on the new source. No publication or external delivery is implied by a local download.

For FS03 and FS08, inspect the Public archive replay run. It uses the pinned US chart v115 with one authorized refresh. If the provider rejects or throttles the download, retain that status and honor the waiting interval. Do not substitute a different file or relabel retention as spike detection. Only aggregate results belong in evidence.
