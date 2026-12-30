# REA-29 · Reporting and recommendations

**B · M005, M008–M010** Public descriptions separate an on-demand briefing, an alert feed and recurring Monday summaries. The strategy playbook describes linked examples, contrasting weak cases and confidence labels. The setup guide gives an example with a two-week research window and three scripts. The number of selected examples in a prompt is a workflow preference. **F · M014** The actual default lookback, report schema, time zone, attachment types, routing rules and per-recipient controls are unknown.

## Independent report contract · E M015–M016

| Field group | Meaning and failure behavior |
| --- | --- |
| Identity | Immutable report ID, revision, workspace, prepared-at time, locale, reporting zone and comparable periods. |
| Coverage | Monitored subjects, latest successful observation by source, missing intervals, retention gaps and exclusions. |
| Findings | Stable finding ID, comparable measure, numerator, denominator, unit, prior value, change, sample size, evidence references and contrary evidence. |
| Interpretation | Confidence rationale, uncertainty and a falsifiable explanation. Absence of a signal in an incomplete feed is not a decline. |
| Decision | One proposed next action, hypothesis, audience, language, control, outcome metric, review date and responsible owner. |
| Distribution | Recipient scope, channel, approval, presentation revision, deduplication key and optional receipt. Keep previews and deliveries distinct. |

Generate all outputs from a single immutable snapshot. A chat answer may show only the highest-priority change, while a full report preserves qualifying evidence. Use a half-open current window and an immediately preceding window of equal local-calendar length. Mark an incomplete day. Compare like publication ages and network definitions. Keep confidence in a recommendation separate from the A–F classification of the underlying research source.

### Fictional worked example

Across two complete seven-day windows, brand Cedar had 3 of 12 eligible clips using a demonstration opening, then 6 of 12. The share increased from 25% to 50%, **25 percentage points**. A second brand supplied no current export. Report the shift for Cedar only. Avoid a market-wide trend claim and abstain from sales or conversion conclusions. A defensible action is a matched test of demonstration versus narration using the same product and audience. Predeclare the relevant completion or response measure and minimum sample before deciding.

Arabic summary example for this synthetic case:

> ارتفعت نسبة المقاطع التي تبدأ بعرض المنتج لدى علامة «سيدر» من ٢٥٪ إلى ٥٠٪. لا تتوفر بيانات حديثة للعلامة الثانية، لذلك لا يمكن تعميم النتيجة على السوق.

### Implemented local export · A · L010

The [static weekly renderer](../../../report.py) accepts the current collection, its revision and a selected language. The browser rejects a stale revision. The standalone command creates a new file only. Each report shows the watch scope, comparable counts, missing denominators, top experiments and embedded supporting observations. A blank watch list explicitly defaults to all imported brands. No network delivery, background refresh, recipient scheduling or confirmed source completeness is provided.

### Acceptance

A reviewer should be able to resolve each finding to the input revision, recalculate percentages, distinguish missing data from zero and identify the recommended experiment. Refuse to calculate a relative increase from a zero baseline. If the entire watch list is empty, return setup guidance. If all sources failed, show missing coverage. For Arabic layouts, check mixed-direction URLs, percentages and brand labels. Withhold delivery on revoked access and avoid duplicate sends after retry. These are test requirements, not evidence that scheduled delivery exists.
