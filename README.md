# Flowstack

**V3.1 · Commercial launch on hold**

[Open the product evidence](docs/flowstack/v31/qualification.md) · [MedScale report](docs/flowstack/v31/medscale/README.md) · [العربية](docs/flowstack/v31/medscale/report.ar.md) · [Offline demo](docs/flowstack/v31/MedScale.html) · [Screenshots](docs/flowstack/v31/verified-ui/) · [83 components](docs/flowstack/v31/components.csv) · [20 journeys](docs/flowstack/v31/acceptance.csv) · [Activation checklist](docs/flowstack/v31/activation.md)

English and Arabic marketing research for teams. The primary product is a hosted workspace with dated comparisons, controlled monitoring and OAuth access for assistants. This engineering branch is on release hold. There is no public signup or live checkout.

[Commercial plan](docs/flowstack/Master-Plan-V3.md) · [Qualification](docs/flowstack/v3/qualification.md) · [Staging](docs/flowstack/v3/deployment.md) · [Customer journeys](docs/flowstack/v3/acceptance.csv) · [Economics](docs/flowstack/v3/economics/README.md)

Use the isolated [test instructions](docs/flowstack/v3/qualification.md) to exercise the hosted application. Public reads include licensed publication headlines, company suggestions and article attention. The hosted Market Explorer distinguishes editorial frequency from measured performance. See the [provider register](docs/flowstack/v31/providers.csv) and [current cost scenarios](docs/flowstack/v31/economics.md). Access to live commercial social and advertising feeds has separate data rights gates.

## Flowstack V2 local edition

[Engineering status](STATUS.md) · [Continuation](CONTINUATION.md) · [Evidence index](docs/evidence/README.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)

The local edition is a marketing research workspace for one operator. It stores observations in SQLite and explains recommendations with dated source records. English and Arabic share the same operations. The core has no subscription requirement. This is an unsigned engineering build. A release decision for each target accompanies the archive. Hosted equivalence, real spike accuracy and automatic speech quality remain open.

## Start

Use [Windows instructions](packaging/Windows.md) or [Linux and macOS build notes](packaging/unix/README.md). The macOS host needs a native Mac build and qualification. From this checkout use Python 3.11+ with SQLite and run `python -B -X utf8 app.py --open`. Allow only local access. Close with Ctrl+C. The default store is workspace.sqlite3 under the operator’s Flowstack application data folder. Use `--db` for an explicit profile. Keep profiles separate from the application directory.

Start with an empty workspace. **Explore demo** loads invented V1 examples. **Data & backup** accepts authorized exports after preview. **Creative studio** can diagnose the last three posts, compare ten examples, plan five shoots and evaluate ad windows. Dated histories give the most useful results. Select a through date to assess staleness. Open a record to save it. Use Brand watch for profiles, Library for saved examples and full search, Trends for comparisons and Creative studio for experiments, text decks and pending Postral proposals.

## Bring data

Use UTF-8 JSON or headered CSV. Fields in the example are required. Duplicate keys, invalid encodings and malformed envelopes abort the import. Off-contract rows appear in the preview. Valid observations can be approved separately. A repeated key with identical facts is ignored. Conflicts remain in the rejection list. Local links must be plain HTTPS source references. The app does not download them. A file using .example as its source host is fictional. Use separate profiles for real and fictional material.

```json
{"schema":"flowstack/2","observations":[
  {"platform":"Reels","account":"lake","id":"31","brand":"Lake","kind":"video",
   "topic":"Coffee","format":"Demo","hook":"Can it fit?",
   "published_at":"2026-01-02T09:00:00Z","observed_at":"2026-01-03T09:00:00Z",
   "views":1200,"url":"https://lake.example/31","source":"https://lake.example/export"}
]}
```

Use whole seconds and an explicit offset. For ad sightings only, use JSON null or an empty CSV cell for unknown publication or view count. Optional comments are an array of strings, JSON-encoded in a CSV cell. See [field definitions](ledger.py). Source post ID, account and platform identify the item. Each observation has a separate stable evidence ID. A new dated collection cannot silently absorb legacy examples. Save a backup before replacement. V1 rows stay in publication-day mode. They never acquire invented observation times.

The input limit is 32 MiB per upload. Split large histories into smaller batches. The first 5,000 posts appear in the interactive view. Full-history tools calculate before paging. Use report export and get_evidence for older citations. Displayed ratios are rounded. A spike flag uses the exact 3× threshold with at least three earlier comparable days and a positive median. An ad's observed interval gives no evidence of profit or continuous delivery.

## CLI and recovery

```
python -B cli.py --db session.db ingest observations.json
python -B cli.py --db session.db ingest observations.json --approve --receipt RECEIPT_FROM_PREVIEW
python -B cli.py --db session.db call diagnose -
python -B cli.py --db session.db backup archive.json
python -B cli.py --db recovered.db restore archive.json --approve
python -B report.py --db recovered.db --out weekly.html --language ar
```

The dash reads a single JSON arguments object on stdin, for example `{"language":"ar","brand":"Lake"}`. Omitting arguments selects defaults. Use `--sequence 1` on a read call to replay evidence as of the first accepted import. This is an arrival sequence within the history. It does not roll preferences back. The restore command is for a trusted history backup into a fresh path, including backups above the browser limit. For legacy backups use ingest on a new profile. Compare counts, citations and notes before switching profiles. Retain the V1 original for downgrade. There is no in-place downgrade. Backups, edited transcript sidecars and exported files remain under your control.

For an independent archive with real daily observations see [provider instructions](docs/flowstack/v2/providers/README.md). It is a limited historical YouTube chart sample with publication-day analysis. No continuous platform feed is included.

## Local API and agents

Start `python -B app.py --db session.db --port 8765` for HTTP on 127.0.0.1. GET /state supplies collection and revision. POST /call with Content-Type application/json. The body contains collection, revision, name and arguments. Include approve=true for authorized writes. A changed snapshot returns 409. Get a fresh snapshot and reconsider the change. GET /backup requires rev and collection query parameters. POST /preview takes base64 bytes and format json or csv with the same snapshot. POST /ingest also requires the returned receipt and confirm=true. Only trusted processes on the same OS account may use this service. It supplies no tenant isolation.

For a local MCP client, choose the installed Flowstack-MCP.exe or the following command and arguments. Use absolute paths.

```json
{"mcpServers":{"flowstack":{"command":"python","args":["-B","/absolute/Flowstack-V2/app.py","--stdio","--db","/absolute/session.db"]}}}
```

Initialize the stdio session and read flowstack://collection. Use tools/list for schemas. Restart a stale session. Writes are disabled unless the operator launches the server with --allow-writes. That flag grants the process local write authority for the session. Never give untrusted agents that authority. There is no public listener or remote deployment. The [runtime catalog](operations.py) and [research operations](research.py) include aliases for 18 published names. Matching names do not establish hosted compatibility. Optional media uses a reviewed bundle directory configured via FLOWSTACK_MEDIA. Use the lowercase SHA-256 of the UTF-8 observation ID plus .json as the filename. [Media guide](docs/flowstack/v2/media/README.md).

Postral proposals contain a pending draft, original links and a generated ID. Review the JSON and choose an existing Postral brand. Only the local operator command can transfer a draft. Use `python -B cli.py --db session.db postral proposal.json --exe ABSOLUTE_EXE --profile ABSOLUTE_PROFILE --approve`. Reuse the identical proposal for an idempotent retry. There is no approval, scheduling or publication operation for the post.

## Evidence and source

- [Master Plan V2](docs/flowstack/Master-Plan-V2.md), [EGM findings](docs/flowstack/v2/egm/consolidated_review_report.md) and [scope](docs/flowstack/v2/input/Plan.md)
- [V1 baseline assessment](docs/flowstack/v2/baseline-audit.md), [component inventory](docs/flowstack/v2/coverage.csv) and [research dashboard](docs/flowstack/deep-rea/REA-41-Dashboard.html)
- [Development performance](docs/flowstack/v2/performance/README.md). Final package metrics accompany the release.
- [OpenCreative MIT license](third_party/opencreative/LICENSE). Original examples and upstream files retain their notices. Python terms ship in the Windows runtime. FFmpeg, OCR tools, language models, speech corpora, optional Postral and commercial APIs are separate. The speech evaluation cites Google FLEURS under CC BY 4.0. The historical chart metadata cites the original CC0 dataset.

Use `python -B -m unittest discover -s tests` and separately `python -B -m unittest discover -s tests/founder_eval`. The browser checks require Playwright and FLOWSTACK_CHROMIUM set to an installed Chromium executable. The additional client matrix uses the Python mcp package 1.30.0 in an isolated test environment. No development dependencies are necessary for the core workspace.
