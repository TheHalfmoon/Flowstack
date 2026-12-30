# Slack sandbox capture

The sandbox validates a Slack-compatible plain text message using an injected, in-memory test callable. It cannot connect an organization to Slack. There is no webhook URL, credential, HTTP sender or vendor SDK. Production delivery and live installation are unqualified.

## Integration

After a successful test mail delivery is committed with state `sent` and a timestamp, call `saas.slack.dispatch(delivery_id)` for daily, weekly or alert reports. The adapter uses that report's existing settlement and never consumes a second report. It rebuilds the message from two current Wikimedia snapshot records. Only the article identifier, two completed dates, their counts and the pageview delta are included. The message excludes the email body, account identity, workspace name, unsubscribe token, credentials, source URLs and private evidence.

Run `python -m django test saas.test_slack --settings=saas.test_settings` for a controlled example. No deployed configuration is required. A test must explicitly provide all the following via Django setting overrides.

|Setting|Required test value|
|---|---|
|TEST, FLOW_SLACK_SANDBOX, FLOW_PUBLIC_DATA|True, with no active data pause|
|FLOW_SLACK_TRANSPORT|In-memory callable accepting a team identifier and a Slack message dictionary. A positive acknowledgement contains ok equal to True and the exact channel.|
|FLOW_SLACK_CONSENTS|A tuple of immutable Consent fixtures. Exactly one must match the workspace, membership, membership generation and report kind. Bind it to the monitor and its approval generation, team and channel. Issue before the report is queued, with a finite aware expiry.|
|FLOW_SLACK_CHANNELS|An independently approved set of (workspace UUID, team ID, channel ID) tuples.|
|FLOW_SLACK_EVIDENCE|An independently approved set of (workspace UUID, monitor ID, monitor generation, team ID, channel ID, snapshot reference) tuples. Both references must be permitted.|

The grant fixtures represent explicit consent in tests. An email subscription alone cannot enable the adapter. Never accept these test settings from a request. Only a separate reviewed integration could collect real consent and validate installation ownership, channel membership, audience and supplier redistribution rights.

## Outcomes

Disabled and suppressed attempts make no transport call. A fresh, authorized report can create one child delivery per parent. Captured records a matching sandbox acknowledgement. An exception or ambiguous acknowledgement produces uncertain and requires review. Duplicate calls never retransmit an attempt. Pending, failed, stale or expired reports, withdrawn monitors, changed membership generations, ineligible roles and missing evidence permissions cannot produce a capture.

The test callable runs under the workspace transaction to keep consent and data checks together. It must be synchronous, deterministic and free of external effects. Any future network integration requires separate authorization, a durable outbox and reconciliation outside that transaction.
