# Implementation addendum · Local pilot

This is the engineering response to the [readiness findings](egm/consolidated_review_report.md). The earlier design is preserved for comparison. A changed implementation does not itself close independent review.

## Checkpoint 1 · Data, replacement and recovery

Use sample.py, engine.py and tests/test_engine.py. A fresh database gets a clearly marked invented demo. The database holds exactly one desk row with id 1, integer rev starting at 1, random collection identity and a UTF-8 JSON document. Reads do not change state. A validated write takes a SQLite write transaction, checks the revision and commits one change. Replacement assigns a fresh identity. Wrong revision fails without mutation. Stdio pins the observed revision, incrementing it on its own writes. Restart a stale client.

Download **Backup** before replacement. It is the original rows, demo flag and local watch, memory, outcomes and feedback, without transient drafts. Importing a backup restores those fields. Importing plain rows resets settings. A creative export separately includes the collection ID, revision, cited rows with comparison records, memory and draft content. Treat both as sensitive plain text. An old export must never resolve against the new collection by ID alone. No database encryption or user isolation is provided. Use a private OS account and encrypted disk.

An import is an object with a rows array. UTF-8 JSON only. 4 MiB of compact row JSON, 5,000 rows, 32 rows per matched group per day, at most 100 comments per row, 512 KiB settings and 6 MiB total HTTP request. Record IDs must be unique. Unknown keys, missing fields or malformed intervals reject the whole collection.

|Field|Meaning|
|---|---|
|id, brand, account, platform, topic, format|Nonempty text up to 128 characters|
|date|UTC calendar date YYYY-MM-DD for the published item or first ad sighting|
|kind|video, image, carousel or ad|
|views|Nonnegative integer through 2^53−1|
|hook, source|Nonempty opening and plain HTTPS attribution, each up to 2,048 characters. No automatic retrieval.|
|last_seen|Optional calendar date on or after date. Defaults to date.|
|visual, review, comments|Optional description, product review and comment string array. Each text at most 2,000 characters. Redact identities before use.|

## Checkpoint 2 · Decisions shared by both clients

Compute history on all rows, before filtering, by exact brand, account, platform and kind. Take the last twelve distinct earlier dates, reduce each to a median and take their median. Less than three dates or a zero denominator yields a null multiple. Rank by descending multiple rounded to four decimals, then views, then ascending ID. Unscored rows come last. Require at least three times baseline before rounding for an outlier. In the demo P1-10 has 16,400 / 1,480 = 11.0811×. Four examples qualify. A ratio alone is no evidence of profit.

Adjacent seven-day intervals end at the maximum last_seen in the collection. Count by publication date. Trend priority = log2((1+current)/(1+prior)) × log2(1+unique current channel/account pairs). Saturation here is sample breadth divided by all active pairs. Coffee has 11 vs 10 and three active pairs, yielding 0.2511. Creator priority = (1 + purchase comments)/(2 + comments), null when no comments. Reviews stay separate. Ads sort by inclusive observed span, then views and ID. Briefings use the latest seven days, selected brands, untested formats first, then audience token match, lift and ID. The procedure does not infer spend or investment return.

## Checkpoint 3 · Clients and workflow

Use app.py, index.html, style.css and ui.js. One loopback HTTP origin, exact Host and same-origin checks. GET /state returns enriched records, revision, collection, settings, demo, as_of, creators, trends and briefing. GET /backup returns the restorable object. POST /replace takes {revision, confirm:true, data}, /demo takes {revision, confirm:true}, /call takes {revision, name, arguments}. JSON only. Bad input 400, wrong origin 403, stale 409, oversized 413, content type 415, storage unavailable 503. Render external text as inert content.

Run python app.py --stdio --db PATH to serve newline-delimited JSON-RPC 2.0. Initialize, send notifications/initialized, then tools/list. Read resources/read with URI flowstack://collection for demo and revision. Invoke tools/call with name and arguments, returning content plus structuredContent containing items, evidence and as_of. Parse errors use -32700, invalid request -32600, unknown method -32601, invalid params -32602. Domain failures return isError. See [18 local contracts](deep-rea/mcp-contracts.json) plus sprint in engine.py and [the complete reference exchange](../../tests/test_engine.py) in test_stdio_workflow. A submitted intent provides context only. No message is sent externally.

## Checkpoint 4 · Creative and media

Reuse creative.py and tests/test_creative.py. Sprint takes product (1–60 characters), optional brand, language en or ar and total budget 0–10,000,000. One language per draft. How it works, why switch, everyday feeling and the main doubt are distinct. Seek two measured patterns and two buyer themes, one reference per concept, no more than two per hostname. Label shortages explicitly. See [shoot and testing guidance](Creative-guide.md). The reference workflow runs Travel cup and كوب السفر and expects four briefs each.

The research track uses media.py and native/build.py, bench.py, delta.c, delta.cpp and delta.rs. A 600-second ceiling, 4 Hz 96×54 grayscale samples, mean absolute difference of 32 and exact borrowed-buffer comparison define this experiment. Runtime remains Python by default. See REA-22 and REA-32 for optional dependencies, commands, timings and gaps.

## Checkpoint 5 · Acceptance

From the project root run `python -B -m unittest discover -s tests -v` for storage, scoring, wire and creative scenarios. Run `python tests/evaluate.py evaluation.json` for the 5,000-row case. Run `node docs/flowstack/deep-rea/check-concept.cjs` on Node 24 for expanded schema constraints. Record failures independently of the draft review. Keep production disabled until the rights, representative-language and deployment gates in REA-38 are satisfied.
