# Research imported ads

Use `research_ads` to review one provider at a time. The reader works on authorized, imported observations. It never requests ads, opens a landing page or contacts an account. The local operation requires the corresponding catalog and ledger integration.

## Choose a provider

| Provider | Accepted platform labels, ignoring case | Explicit status | Unsupported mapping |
|---|---|---|---|
| `google` | Google, Google Ads | `google_status` records ENABLED, PAUSED or REMOVED | The generic `active` flag cannot establish a Google status. Enabled does not establish delivery. |
| `meta` | Meta, Meta Ads, Facebook, Facebook Ads, Instagram, Instagram Ads | Boolean `active` records active or inactive | No Google status is inferred. Inactive does not establish a permanent stop. |

Only `kind=ad` qualifies. A legacy Paid label, a YouTube video and a TikTok ad are outside both scopes. The original platform, account and raw ad ID define each history. Equal ad IDs on distinct accounts or platform labels remain separate.

The result uses the latest eligible sighting for the opening, format, campaign, landing page, views, clicks and impressions. Missing values stay null. The latest explicit status may come from an earlier sighting. Inspect `status_id`, `status_source` and `status_observed_at` to check that record. A missing status stays unknown until a source supplies one. The first explicit state and each change appear in `status_changes`.

## Reproduce a scan gap

Import this fictional JSON in a separate demo profile and review the proposed rows before approving them.

```json
{
  "schema": "flowstack/2",
  "observations": [
    {
      "platform": "Meta Ads", "account": "lake", "id": "7", "brand": "Lake",
      "kind": "ad", "hook": "Which lid?", "topic": "Coffee", "format": "Image",
      "published_at": null, "observed_at": "2026-03-02T08:00:00Z",
      "views": null, "active": true,
      "source": "https://lake.example/meta-export", "url": "https://lake.example/meta/7"
    },
    {
      "platform": "Google Ads", "account": "lake", "id": "7", "brand": "Lake",
      "kind": "ad", "hook": "Which lid?", "topic": "Coffee", "format": "Search",
      "published_at": null, "observed_at": "2026-03-02T08:00:00Z",
      "views": null, "google_status": "PAUSED", "impressions": 100, "clicks": 0,
      "source": "https://lake.example/google-export", "url": "https://lake.example/google/7"
    }
  ]
}
```

Pass these arguments to `research_ads` for the Meta review.

```json
{"provider":"meta","account":"lake","failed_scans":["2026-03-06"],"language":"en"}
```

The reported state remains active. The last sighting is March 2 and the observed span stays one day. March 6 appears only as a failed scan date and advances the review horizon. Switching to `{"provider":"google","account":"lake","language":"ar"}` returns the independently paused Google ad with zero clicks.

## Interpret the result

- `failed_scans` supplies one to five distinct UTC dates for the selected provider and exact account. These are operator annotations for this query. They have no observation IDs and are never saved as sightings. Dates before an ad's first sighting or after `as_of` are excluded. A failed attempt and a successful attempt can share a date.
- `as_of` includes the entire requested UTC day. Without it the horizon is the latest scoped sighting or supplied failure date. With neither, the horizon is unknown. `account` and `brand` match exactly. Optional `q` searches the history for a folded substring, including earlier hooks, campaign names and raw IDs. `matched_id` cites the latest match while `id` cites the latest sighting.
- `days` includes both UTC observation dates. A known publication timestamp is separate. This differs from the existing Meta creative scenario which can start at publication. `sightings` counts observations and `observed_dates` counts distinct UTC dates. Legacy intervals have no measured sighting counts. A legacy interval ending after the cutoff is excluded in full.
- Results sort by descending span, then descending latest views with unknowns last, then ascending citation ID. `offset` starts at zero. `limit` defaults to 50 and allows 1–100. Evidence IDs cover only returned histories, ordered by result and observation time.
- `creative_variants` counts distinct exact opening and format pairs within a single ad. This measure cannot establish variant lineage, scaling, continuous delivery, spend or profitability. The reader cannot verify provider coverage or generate scan receipts.

Run `python -B -m unittest discover -s tests -p "test_ad_research.py"` for the synthetic P040 and P041 checks. These exercise the projected archive. Provider access, external status verification and live scan scheduling remain outside these checks.
