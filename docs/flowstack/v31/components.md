# Commercial component reconciliation

This review follows all 83 original [Deep REA components](../deep-rea/product-components.csv) in order. [Open the V3.1 register](components.csv). The [V2 qualification matrix](../../evidence/matrix/current.csv) and [V3 customer journeys](../v3/acceptance.csv) remain separately dated records. The hosted service is the subject of the current assessment. **Commercial release remains on hold for all 83 components.**

## Revisions and method

The base is [956454e5](https://github.com/TheHalfmoon/Flowstack/tree/956454e50323096627e3c176cb764a957bf13e6d). The hosted implementation and test locations resolve against [the reviewed product revision](https://github.com/TheHalfmoon/Flowstack/tree/8694f01c0090d203d229b98528fe7bdafff45986). This includes the [ten provider contracts](https://github.com/TheHalfmoon/Flowstack/tree/4b168d85077d88f533a07a4013162393782315a5), gated channel handling, recovery logic, billing updates and the market explorer. The register checks the merged application tree before the evidence-only update.

Each row preserves the previous V2 status, a reference implementation, its test source and its original functional criterion. Implementation and test lists use a vertical bar between repository paths. The first path is the leading implementation or test for this review. A test location can be a related smoke test or a retained local regression. It does not by itself prove every behavior named in the acceptance column. For components without a hosted equivalent, the source and test refer to the surviving local or simulated behavior. The commercial acceptance test is an additional, independently observable check. Run both criteria with authorized examples in English and Arabic, appropriate tenant roles and a second workspace that must remain isolated. Keep providers, credentials, test recordings and customer records outside the repository.

| Implementation status | Components | Interpretation |
|---|---:|---|
| Hosted flow | 18 | User-facing routes and supporting logic exist. Full release checks remain. |
| Hosted logic | 22 | The hosted service can execute a bounded operation on supplied or authorized inputs. |
| Partial | 30 | Some of the intended interaction or data exists, with specific gaps. |
| Controlled adapter | 6 | A real interface exists, with checks against controlled inputs. Supplier acceptance is outstanding. |
| Local only | 7 | Current evidence applies to an operator tool or client, outside the hosted service. |
| Hosted gap | 0 | Every original row has a recorded hosted, partial, controlled or local assessment. Seven features remain local only. |

The [V3 qualification record](../v3/qualification.md) attributes its own test counts and skipped infrastructure checks to a different revision. This reconciliation reviewed code paths and test definitions, preserved the prior criteria and validated file references. It does not represent 83 new passing executions. New official API tests use controlled response bodies. No paid API, production merchant, licensed social dataset or customer communication was activated.

## Review findings

- The explorer can group imported observations and permitted source signals. Adjacent seven-day publication counts describe frequency. Imported baselines, article pageviews, social engagement, owned advertiser impressions and observed ad spans answer different questions. Verify each with its own unit, source, sample size and clock.
- First-party headline feeds and Wikimedia data offer limited public coverage. The [social activation checklist](providers.md) documents the separate rights required for ten additional channels. A disabled connector cannot close a live marketing requirement. A scope grant must be rechecked before display, after revocation and during backup recovery.
- A tested HTTP route or SDK response covers one interaction. Review mobile layouts, assistive technology, real consent, independent reference data, PostgreSQL concurrency and restoration on the integrated revision. Verify the exact customer workflow before changing a status.
- Private double opt-in, chart credit accounting and disclosure-bound review now have hosted code and tests. An internal review date does not schedule a TikTok post. Never use a local exercise or a draft export to claim account-backed delivery.

## Recheck after changes

Review the CSV directly. Compare every ID, title, previous status and original criterion to the preserved records, and validate every path against the exact source tree under review. Update the product revision and counts here when classifications change. Rerun the relevant legacy tests and hosted suite described in [qualification](../v3/qualification.md), then capture independent test evidence, configuration, date and failures for each proposed promotion. A release decision requires a separate commercial assessment.
