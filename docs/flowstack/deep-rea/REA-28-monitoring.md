# REA-28 · Monitoring and change detection

**B · M005, M009–M010** The references distinguish choosing targets, reading a briefing and feeding new posts and ads into user-defined alerts. The pricing material describes morning checks and Monday Slack and email delivery. The tool list names company, account, topic, format and hook targets. **F · M014** The exact polling interval, time zone, delivery guarantees, target counting rules, duplicate handling and latency of those alerts are not established. A statement of continuous coverage is insufficient for a real-time guarantee.

## Independent design · E M015–M016

The local contract supports a brand watch list and a changes read with an optional time boundary. Periodic ingestion, destination subscriptions and entitlement enforcement are separate work. Starting with local data, an explicit refresh is a valid trigger. Avoid implying that a refresh fetched anything externally.

**State and clocks**

- Maintain a distinct workspace, subject type, canonical subject ID and active interval for each watch. Add the same active subject idempotently. Removal stops future scheduling while preserving permitted historical comparisons.
- Use publication time for content cohorts, observation time for changes and ingestion sequence for replay. Display the last successful observation per source and a separate last attempt. A failed attempt cannot advance freshness.
- Start each run with a fixed high-water mark. Read records after the last committed position through that mark. Order ties by stable sequence. Commit the cursor only after persisting both normalized changes and pending delivery records atomically.
- Keep one event key per workspace, source object, change kind and source revision. Retries reuse that key. A later correction is a new revision. A late arrival can belong to an earlier publication cohort while appearing in the current observation run.
- Mark a previously visible ad as absent from a sample when the source omits it. Require explicit closure or a declared repeated-check policy before calling it stopped. Source failure, partial coverage and removal requests are different states.

**Worked fixture** · At sequence 41, ad A is observed active. At 42 the import fails. At 43 a complete snapshot omits A. At 44 the original revision is replayed. At 45 the source explicitly reports closure. Expected output is one initial observation, a freshness warning, a qualified absence and a single confirmed close. The replay cannot create another launch. The failed attempt cannot support an inference of zero new ads.

**Cadence choice** · Use a workspace-local morning deadline and record actual time in UTC. Compute the next run in the workspace time zone to survive daylight-saving transitions. A local machine waking after the deadline should run once with backlog coverage, then resume the schedule. For a future hosted deployment, delay a failed source independently and use a bounded retry policy. Never infer permission to collect or redistribute data from demand for fresh results.

**Release checks** · Test repeated adds, remove-during-run, tied timestamps, late records, interrupted commits, replay, source failure and opt-out immediately before delivery. Report run completeness, oldest successful observation and duplicate-event count. Backlog and failed imports must remain visible in reports.
