# Flowstack V1 component audit

The [component register](coverage.csv) reconciles all 83 V1 components against the local application. **Three perform the core task locally, 42 have partial support and 38 lack the requested behavior.** No hosted parity has been verified. These figures describe the V1 snapshot before any V2 changes.

| Domain | Local | Partial | Absent | Total |
|---|---:|---:|---:|---:|
| Entry | 0 | 5 | 5 | 10 |
| Public research | 1 | 14 | 7 | 22 |
| Intelligence | 2 | 10 | 3 | 15 |
| Workspace | 0 | 7 | 6 | 13 |
| Subscription and privacy | 0 | 1 | 9 | 10 |
| Classic | 0 | 0 | 7 | 7 |
| Unobserved | 0 | 5 | 1 | 6 |
| **Total** | **3** | **42** | **38** | **83** |

## How to read a row

- **Local** means the primary analyst action can be completed on imported data with a relevant result check. P018 shows a hook family and relative views, P045 ranks creators by a comment-based intent estimate, and P046 produces cited draft scripts. The additional tests in the register remain proposals.
- **Partial** means a portion of the action exists, with a missing step, materially different rule or unimplemented interface. For example, P021 uses three times the view baseline. The cited public rule describes twice the baseline and a distinct unit for some carousels.
- **Absent** means the requested operation could not be located in the V1 runtime. Specifications, the conceptual schema, research dashboards and vendored reference code do not implement application behavior.
- **No evidence** is recorded independently. A test field of `none` means no related check was identified. A documentary grade of F means upstream behavior was unobserved. Neither decides the local code status.

The sources are `docs/flowstack/deep-rea/product-components.csv` and `functional-parity.csv` under the same directory. IDs, names, domains, grades, evidence keys and original checks agree across the 83 pairs. Grades cover 51 published claims (B), 22 visible controls or displays (C), four historical reports (D) and six unobserved behaviors (F). The new acceptance criteria and dependencies are engineering proposals. External services can be represented by fixtures when testing local behavior. No external authorization or product equivalence follows from a fixture.

## Changes to the earlier mapping

| Earlier finding | What the application actually does |
|---|---|
| P025 Markdown handoff | Weekly reports use HTML. Drafts and backups use JSON. No Markdown renderer exists. |
| P030 Time chart | The chart displays previous view counts. Calendar dates cannot establish posting hours or daylight-saving offsets. |
| P035 Text breakdown | Labels apply to comments and reviews. There is no text-post argument analysis. |
| P049 Saved research | A backup preserves the collection. There is no individual bookmark command. |
| P006 Product intake | The creative studio accepts a product name, including Arabic. It lacks the broader onboarding profile flow. |

Of the 48 prior analogues, 3 are Local, 41 Partial and 4 Absent. Of the 27 prior Open entries, P006 is Partial and the other 26 are Absent. All seven Classic entries and the previously Unknown role dialog are Absent locally. P079–P083 have partial local behavior despite unknown upstream controls.

## Evidence and verification

Code and test paths refer to line numbers in the original Flowstack root. The V1 manifest had SHA-256 `4bc1889d14615fdc072a947b55f111fed23909b2ce2dc21e9d125fe037293db2`. All 136 listed files matched. The register was checked for ordered IDs P001–P083, nonempty fields, existing locator files, valid line ranges and a lossless CSV round trip.

Forty rows have at least a related test. Several cover only a response shape, an adjacent operation or a positive path. Five code-backed rows lack a related check, covering market input (P002), company shortcut (P003), hook taxonomy (P031), account attribution (P039) and loading state (P080). The other 38 rows lack the runtime behavior and a corresponding test.

This audit reran the nine non-HTTP tests in `tests/test_engine.py` and four tests in `tests/test_creative.py`. All 13 passed. HTTP, browser and media checks cited in the register were inspected without rerunning them during this audit. No hosted account, network provider or live delivery was used.
