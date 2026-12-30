# Offline plan and entitlement simulation

This is a deterministic exercise for the [component register](evidence/matrix/qualification.csv). The dated prices and terms are invented engineering fixtures. No commercial terms were copied or approved. Flowstack remains usable offline with no purchase. This module cannot collect money, authenticate a person, contact a provider, create images, or change an application profile. The desktop and MCP values are labels for exercising one policy in memory. Actual client integration and hosted parity remain open.

Run these commands from the repository root on an authorized development runner.

```sh
python -B -m unittest discover -s tests -p test_policy.py -v
python -B local_policy.py
```

Use one UTF-8 JSON object per line in a single process. The library equivalent is `Sandbox().apply(command)` from local_policy.py. Retain the same Sandbox instance for a sequence. Every CLI response carries `simulation=true`. Malformed input produces a line error and leaves the next command available. The process exits with code 1 after any rejection. Closing it discards the entire session.

## Terms dated 30 December 2026

|Plan|USD minor units per term|Term|Watch slots|Seat slots|Workspace slots|Lookup allowance|Image credits|
|---|---:|---|---:|---:|---:|---|---|
|solo|3001|30 days|10|1|1|100 per 7 days|12 per term|
|studio|8101|90 days|50|5|3|800 per 30 days|60 per term|

One minor unit equals one cent. Slots are concurrent limits. Only image credits are metered here. The other quotas are comparison fields. All terms have fixed durations in UTC with an exclusive cutoff. The initial clock is 1 January 2027 00:00 UTC. Advance only forward and before 2031. Trial length is seven days.

## Example session

This sequence starts a simulated paid term, confirms a mid-term change, then exercises a failed renewal. The second settlement replays the historical result without another restoration.

```jsonl
{"op":"catalog","language":"ar"}
{"op":"start","actor":"operator","approve":true,"plan":"solo","trial":false}
{"op":"advance","actor":"operator","approve":true,"to":"2027-01-16T00:00:00Z"}
{"op":"preview","actor":"operator","approve":true,"plan":"studio"}
{"op":"confirm","actor":"operator","approve":true,"quote_id":"quote-1"}
{"op":"advance","actor":"operator","approve":true,"to":"2027-04-16T00:00:00Z"}
{"op":"fail","actor":"operator","approve":true,"invoice_id":"invoice-3"}
{"op":"access","surface":"desktop","actor":"analyst","capability":"research"}
{"op":"access","surface":"mcp","actor":"analyst","capability":"research"}
{"op":"settle","actor":"operator","approve":true,"invoice_id":"invoice-3"}
{"op":"settle","actor":"operator","approve":true,"invoice_id":"invoice-3"}
{"op":"status","actor":"operator"}
```

## Policy boundaries

|Component|Local decision and executable expectation|
|---|---|
|P009|The unverified guest has no paid capabilities. The verified analyst can use research only. A verified operator may also use images and, on studio, team capabilities. A fixture selector supplies no proof of real identity.|
|P061|Start with trial set to true. Cancel before the cutoff and advance beyond it. The trial ends with zero invoices. An uncanceled trial creates a simulated due invoice at rollover.|
|P062|Catalog exposes both prices, all quota units, periods, reset schedules and a simulation notice in English or Arabic.|
|P063|Preview quotes an immediate change. Discard by quote_id leaves plan, revision and balance untouched. Confirm applies that exact quote once and starts the new term. A clock or state change invalidates the pending quote. One pending quote may exist at a time.|
|P064|A due invoice suspends paid capabilities. Fail records a simulated rejection. Settle by invoice_id restores access once. Replays never grant a second restoration or reactivate an expired term. An unresolved invoice becomes void at the next cutoff.|
|P065|Cancel stops renewal. An active term retains capabilities until the displayed cutoff. Canceling when already due or failed voids that unpaid period immediately.|
|P073|Reserve a positive integer number of units with a fixture identifier such as job-1. A failed job uses release. Complete charges a held reservation once. A closed job cannot change outcome. At the cutoff all unresolved reservations are released.|

Read operations are catalog, status and access. Every other command requires actor operator and explicit boolean approve set to true. The surface values are desktop and mcp. No real identity, contact address, account identifier or payment detail belongs in this exercise.

The time credit is the old price multiplied by the exact remaining seconds divided by the old term seconds. The usage cap multiplies the same price by unused image credits divided by the term allowance. Both are rounded to the nearest minor unit with half-cent ties rounded up, using integer arithmetic. The smaller amount is credited. Existing carry is deducted before any new amount becomes due. Surplus carry rolls forward within the same session. Plan changes require no outstanding reservations. A confirmed change simulates immediate settlement. The example above credits 1,501 cents and applies 6,600 cents to the new term. No tax, refund, currency exchange, real billing calendar or paid transaction is represented.

This exercise is sequential and ephemeral. Integrated principal verification, shared transactional storage, concurrent settlement, approved commercial terms, sandbox-provider evidence and installed UI/API/MCP tests remain separate release gates.
