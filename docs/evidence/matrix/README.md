# Flowstack V2 qualification

**Complete product qualification remains on hold.** Of [83 inherited components](qualification.csv), 15 met the specified local check, 43 have partial support and 25 are absent. All 83 remain unverified against the hosted reference. No A–L domain has full qualification.

The [release record](../release.json) identifies revision `881c38857a6b93819cc9b86604dfdca357f74eaf`, environments, commands and test outcomes. The matrix preserves the original checks and engineering criteria from `docs/flowstack/v2/coverage.csv` and reference rules from `docs/flowstack/deep-rea/product-components.csv`. B denotes a published claim, C a visible control, D a historical account and F an unobserved behavior. Astra owns integration. Functional roles and FS stages identify where each remaining action belongs.

**Local check met** applies only to the named action on a fixture, including tool output where indicated. **Partial** means a step or test is missing or the implementation uses a different rule. **Absent** means no implementation of the requested action was located. For absent rows the locator points to the relevant boundary. Related tests show only the behavior described in that row. No score implies provider rights, paid access or acceptance of an entire surface.

## How to reproduce the checks

- **Q** points to a function in [probes.py](probes.py) and an ID in [probes.json](probes.json). On Windows with Playwright Chromium, FFmpeg and ffprobe, run `python -X utf8 -B <matrix>/probes.py <new-output.json>` from the source root. Use a fresh output path. The 37 observations span 26 components and include confirmed limitations. Input hashes and tool versions accompany the results.
- **C** identifies calls in `tests/clients.py`. SDK stdio, HTTP and CLI agreed on 70 operations each after ignoring the generated draft UUID. Equality alone cannot establish correctness. **F** refers to `tests/acceptance.py` and `tests/scenario_fixture.py`, covering 24 bilingual founder runs plus eight CLI checks. **D** is `tests/desk_smoke.py`. **T** names another test under `tests/`. A value of none means no relevant execution was identified.
- The [first run](probes-first.json) and [original probes](probes-first.py) cover revision `1ffadbec6231ddaee2d77045bed9b170b0f4a0ea`. Final checks confirmed zero requests for whitespace, matching report registers of 32 IDs and dates, distinct objection counts with occurrences retained, and two dated status changes after reopening. The first run is historical.

## Original master scope

The following crosswalk uses section 08 of `docs/flowstack/v2/master-excerpt.txt`. Numbers refer to the P IDs in the CSV. The 83 reference controls cover only part of the master scope.

|Domain|Evidence on the local build|Remaining work|
|---|---|---|
|A · Brand|006–008, 026, 048–050. Profiles, voice and product fields, audience memory and separate database files.|Website onboarding, inferred industry and audience, positioning, scoped profiles and shared workspace permissions.|
|B · Competitors|012–016, 039, 047, 052–053. Topic overlap, posted history, watch filters and two rankings.|Verify official and creator links, measure growth, cadence and strategy changes, deliver distinct alerts.|
|C · Social|033, 042, 076. Manual CSV and JSON plus a historical US YouTube chart adapter. See `docs/flowstack/v2/providers/README.md`.|Qualify owned and authorized live access separately for TikTok, Instagram, Facebook, YouTube, Shorts, X, LinkedIn, Reddit, Threads and Bluesky.|
|D · Viral|018, 021, 028, 038, 042. Age-matched lift, exact 3× detection, velocity and topic activity.|Independent current labels, acceleration, engagement quality, early signals, decay, propagation and category calibration. Historical retention and synthetic scores cannot establish live accuracy.|
|E · Ads|032, 040–041. Imported Meta windows, related creative, hooks, landing URLs, offers and calls to action.|Verify Meta, Google and TikTok feeds, delivery state, families, landing comparisons, fatigue and change detection. No profit inference.|
|F · Hooks|017–019, 031, 036–037. Opening extraction, text, three families, overlays and variations.|Validate audio and attention patterns, classification, editable formulas and performance by hook.|
|G · Video|034–036. Cuts, frames, OCR, timed text and versioned edits. See `docs/flowstack/v2/media/README.md`.|Qualify natural speech including Saudi and mixed clips, shot meaning, pacing, visual product recognition and narrative analysis.|
|H · Customer voice|043–044. Bilingual keyword labels, reviews, cited excerpts and normalized message counts.|Preserve true message identity and validate complaints, requests, vocabulary, sentiment and multilingual topic clustering.|
|I · Creators|039, 045. Creator fit uses topic overlap and a smoothed buying-question proxy.|Qualify relevance, engagement, brand fit, history and collaboration recommendations using independent labels.|
|J · Creative|037, 046–047, 071–072. Briefs, scripts, shooting plans, calendar, variants and text slides. The Postral test covers local approved X and Threads drafts.|Review factual claims, captions, platform adaptations, storyboard quality, asset rights and rendered carousels.|
|K · Monitoring|020, 024–025, 028–030, 052–056, 083. Personalized briefing, watched brands, weekly HTML and Markdown, adjacent periods.|Schedule daily and weekly delivery, archive revisions, and test custom alerts, consent, email and Slack retries.|
|L · Experiments|050–051 plus `research.py` record_test and compare_campaigns. Dated decisions, hypotheses, metrics, variants and observed rates.|Test controlled baselines, uncertainty, history-driven recommendations and learning from prior campaigns.|
