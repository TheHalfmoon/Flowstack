# Public reference lookup and optional provider reads

The [reader](../provider_live.py) keeps three sources separate. The offline reference set consists exclusively of original fictional examples. A live adapter must be bound explicitly by a trusted host. The historical connector exposes only cache status here. No path accepts a workspace or makes a private profile public.

## Offline reference methods

```python
from provider_live import lookup, live_search

snapshot = lookup("get_brand_snapshot", {"brand": "Sage", "limit": 100})
assert snapshot["status"] == "synthetic"
assert len(snapshot["items"]) == 8
assert live_search({"query": "travel"})["status"] == "disabled"
```

| Method | Filters | Returned examples |
|---|---|---|
| `get_whats_working` | Optional exact `niche`, `platform` | Above-baseline examples ranked by lift |
| `get_working_formats` | Optional exact `niche`, substring `query` against the format name | Example count, distinct brands, median lift and a representative ID |
| `get_brand_snapshot` | Required exact `brand` | Recent fictional videos and ads |
| `get_hook_examples` | Optional exact `niche`, `type` | Openings with type, brand, date, format and ID |

Filters ignore case. Use niche Travel, platforms Reels, TikTok or Shorts, brands Sage, Dune or Birch, and opening types question, number or direct. The fixture holds twelve examples for each brand. The three preceding daily counts form a rolling median, seeded with 100, 120 and 110 views. This illustrative comparison is independent of the workspace scoring contract.

Each method defaults to eight results and clamps larger positive integer limits to eight. Unknown methods and fields are rejected. A zero-result query indicates no fixture match. It says nothing about market activity. The cap is a local design choice. The [research record](flowstack/deep-rea/REA-25-mcp.md) documents example limits without establishing a server maximum.

These names are scoped to the isolated reader. Never forward a lookup to the similarly named workspace tools. The reader accepts no caller-selected datasets, approval flags, profile identifiers or file paths.

## Optional provider contract

`live_search(args, provider=None)` is disabled by default. This repository installs no current market provider. A trusted operator must separately establish a source agreement, allowed public fields, rights, cost limits and approved access. Never register a private data source. Do not accept provider objects or callback configuration from request JSON.

A host can bind one long-lived `PublicProvider(name, host, read)` object per approved source. Its read-only callback must honor the keyword arguments `query`, `limit` and `timeout` in seconds. Only a nonempty query of up to 128 characters and an explicit Boolean `approved=true` authorize one call. The host must confirm operator intent before allowing that flag. Only the query string, capped limit and five-second timeout are passed to the callback. The adapter is responsible for enforcing the timeout. No automatic retries occur.

Results contain exactly `id`, `title` and an HTTPS `url` on the fixed host with no query or fragment. The response includes provider, retrieval time in UTC, retrieval date and source IDs. Unapproved fields, repeated IDs and unexpected links invalidate the entire requested page. Outages return an empty result and omit exception details. A disabled provider, an outage and a successful empty response have distinct statuses.

Each live instance counts attempted reads, including failures, against sliding windows of 15 per 600 seconds and 40 per 86,400 seconds. This is a local process guard. It cannot enforce provider billing, cross-process quotas or per-IP rules. No application here calls the service described in the research record.

`chart_status(chart)` accepts a host-owned [Chart](../connectors.py) instance. It exposes normalized state, source and refresh time for the pinned US chart. It never reads chart rows or refreshes the archive. A fresh cache still contains historical data.

Run `python -B -m unittest discover -s tests -p "test_provider_live.py"` to check caps, isolation, attribution, missing providers, outages and rate windows. These synthetic tests do not establish live availability or production publication rights.
