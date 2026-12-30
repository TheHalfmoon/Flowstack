# Flowstack · Local research pilot

Open **Start Flowstack.cmd** on Windows, or run `python -B -X utf8 app.py --open` from this folder with Python 3.11 or later. On Linux use python3. The standard-library app starts a local server on a free port and opens the browser. Keep the terminal open. Press Ctrl+C there to stop. Opening index.html directly will not start the application.

A new database shows **66 fictional records**. No account, billing, remote inference, scraping, publishing or paid API is required. No external web service is contacted by the pilot. Default storage is flowstack.sqlite3 beside app.py. Use `--db PATH` for a separate collection. Keep each database and all exports in a private folder on a trusted machine.

## Five-minute evaluation

1. In **Briefing**, open the highlighted item. Its 16,400 views are divided by a 1,480-view baseline computed from nine earlier dates. Inspect those observations.
2. In **Library**, select ads and search. The default compares observed calendar spans. These are incomplete histories. In **Audience**, compare the original quotes to the heuristic labels.
3. Follow a company under **Brands**. Save a target audience or format outcome in **Memory**. Reopen the briefing. Its seven days end at the last available observation.
4. Open **Creative studio**. Try *Travel mug* or *كوب سفر*, choose a language and a total test budget. Download the plan and its evidence. The draft is a filming hypothesis for human review. No spend occurs.
5. Use **Data & backup** to save the current document. Import only redacted JSON you have the right to analyze. Confirming a replacement clears local settings unless they are in the restored backup. Drafts must be saved separately. The included [example](example.json) uses invented data and reserved .example addresses.

Choose **Download briefing** to save a readable HTML report in the current interface language. The report contains evidence and prior records. Keep it private. For a repeatable local export use `python report.py --db flowstack.sqlite3 --language ar --out briefing-ar.html` with a new destination filename. It uses the latest observation date in the collection. It does not refresh or deliver data externally.

[Import rules and recovery](docs/flowstack/Implementation-addendum.md) · [Creative guide](docs/flowstack/Creative-guide.md) · [Research dashboard](docs/flowstack/deep-rea/REA-41-Dashboard.html) · [Master Plan V1](docs/flowstack/Master-Plan-V1.md)

## Local agent connection

Configure your MCP client to run the absolute Python executable with arguments `-B`, the absolute app.py path, `--stdio`, `--db` and the same absolute database path as the browser. Use a trusted client. Content disclosed to a connected model is subject to that client's own data handling. The local process can read records and edit watches, notes, outcomes and feedback. Restart it after another client modifies the database. There are 18 independent research operations and one additional sprint tool. Remote protocol compatibility has not been established.

## Verify

```text
python -B -m unittest discover -s tests -v
python -B tests/evaluate.py evaluation.json
node docs/flowstack/deep-rea/check-concept.cjs
python -B media.py --help
```

Optional UI checks use Python Playwright with Chromium. Run `python -B tests/browser_smoke.py` and `python -B tests/dashboard_smoke.py`. Set FLOWSTACK_CHROMIUM to a local compatible executable if it is outside Playwright's default location. These are development checks. Chromium is unnecessary for running the standard-library server.

Node 24 is only needed for the separate schema check. The optional media command requires FFmpeg and FFprobe. See [media setup and limits](docs/flowstack/deep-rea/REA-22-Media.md) and [native comparison](docs/flowstack/deep-rea/REA-32-Native.md). No downloaded models, media files or compiled binaries are bundled. The main workflow needs none of them.

## Evidence and reuse

The project includes an unmodified MIT reference checkout of [OpenCreative](third_party/opencreative/LICENSE), copyright 2026 Volume Marketing LLC. Its reference instructions and evaluator can refer to external services. They are never invoked by this application. The adapted creative workflow retains the license notice. The documentary comparison lives in docs, separate from runtime inputs. Local tools load only the independent mcp-contracts.json from that directory. The original engineering prompt referenced by the supplied directive was unavailable. No proprietary implementation, service permission, verified parity or production approval is claimed.

The [qualification record](docs/flowstack/Qualification.md) lists what was tested. This pilot is unsuitable for shared hosting, regulated data, automatic publishing or unattended commercial decisions.
