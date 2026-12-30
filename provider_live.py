"""Independent offline public examples and an optional host-bound read adapter.

The four example reads accept no workspace, rows, source URL or caller-selected
provider. Client requests cannot register a provider or mark data public.
"""
from datetime import date, datetime, timedelta, timezone
from itertools import islice
import re
from statistics import median
from threading import Lock
import time
from urllib.parse import urlsplit


CAP = 8
_FILTERS = {
    "get_whats_working": {"niche", "platform"},
    "get_working_formats": {"niche", "query"},
    "get_brand_snapshot": {"brand"},
    "get_hook_examples": {"niche", "type"},
}
# Original illustrative text. No imports, private workspace, saved notes or files.
_EXAMPLES = (
    ("Comparison", "question", "Which {item} fits a small bag?"),
    ("Tutorial", "number", "Three ways to pack a {item}."),
    ("Demonstration", "direct", "Watch this {item} in the rain."),
    ("Checklist", "number", "Four things to check before choosing a {item}."),
    ("Unboxing", "direct", "Here is what comes with the {item}."),
    ("Challenge", "question", "Can a {item} survive the commute?"),
    ("Routine", "direct", "Start the morning with a clean {item}."),
    ("Time trial", "number", "Ten seconds to put away a {item}."),
    ("Close-up", "direct", "Look closely at the edge of the {item}."),
    ("Field test", "question", "What happens when this {item} gets cold?"),
    ("Care guide", "number", "Two ways to clean a {item}."),
    ("Question box", "question", "What should we test on the {item} next?"),
)


def _require(condition):
    if not condition:
        raise ValueError("Invalid public lookup request")


def _limit(args):
    n = args.get("limit", CAP)
    _require(type(n) is int and n > 0)
    return min(n, CAP)


def _text(value, size):
    _require(isinstance(value, str) and value == value.strip() and 0 < len(value) <= size
             and not re.search(r"[\x00-\x1f\ud800-\udfff]", value))
    return value


def _examples():
    for index, (brand, product, platform) in enumerate((
        ("Sage", "bottle", "Reels"), ("Dune", "pouch", "TikTok"), ("Birch", "cup", "Shorts")
    )):
        # Three warm-up dates followed by twelve consecutive observation dates.
        counts = [100, 120, 110]
        for i, (style, opening, pattern) in enumerate(_EXAMPLES):
            views = 160 + index * 9 + i * (15 + index)
            baseline = median(counts[-3:])
            counts.append(views)
            yield dict(id=f"example-{index}-{i + 4:02}", brand=brand, platform=platform,
                       kind="ad" if i == 11 else "video", niche="Travel", format=style,
                       type=opening, hook=pattern.format(item=product),
                       date=str(date(2026, 1, 4) + timedelta(days=i)),
                       views=views, baseline=baseline, lift=round(views / baseline, 4))


def lookup(method, args):
    """Read an immutable synthetic reference set. No private client fallback."""
    _require(isinstance(method, str) and method in _FILTERS)
    _require(type(args) is dict and args.keys() <= _FILTERS[method] | {"limit"})
    cap = _limit(args)
    if method == "get_brand_snapshot":
        _require("brand" in args)
    filters = {key: _text(value, 128).casefold() for key, value in args.items() if key != "limit"}
    query = filters.pop("query", "")
    rows = [x for x in _examples() if all(x[k].casefold() == v for k, v in filters.items())
            and query in x["format"].casefold()]
    rows.sort(key=lambda x: (-x["lift"], x["id"]))
    if method == "get_working_formats":
        groups = {}
        for x in rows:
            group = groups.setdefault(x["format"], [])
            group.append(x)
        rows = [dict(id=g[0]["id"], format=key, examples=len(g),
                     brands=len({r["brand"] for r in g}), median_lift=median(r["lift"] for r in g))
                for key, g in groups.items()]
        rows.sort(key=lambda x: (-x["median_lift"], x["format"]))
    elif method == "get_hook_examples":
        rows = [{k: x[k] for k in ("id", "brand", "hook", "type", "format", "date")} for x in rows]
    elif method == "get_brand_snapshot":
        rows.sort(key=lambda x: x["date"], reverse=True)
    else:
        rows = [x for x in rows if x["lift"] > 1]
    page = rows[:cap]
    return dict(status="synthetic", provider="Flowstack examples v1", as_of="2026-01-15",
                total=len(rows), items=page, evidence=[x["id"] for x in page])


def _utc(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def chart_status(chart):
    """Inspect the pinned historical cache only. Never refresh it or export records."""
    import connectors
    _require(type(chart) is connectors.Chart)
    result = dict(provider="US chart v115", source=connectors.DATASET, historical=True,
                  status="unavailable", retrieved_at=None)
    try:
        meta = chart.status()
        if meta["state"] in ("empty", "deleted", "unavailable"):
            result["status"] = meta["state"]
        elif (meta["state"] in ("fresh", "stale") and meta["source"] == connectors.DATASET
              and meta["csv_sha256"] == connectors.CSV_DIGEST):
            result.update(status=meta["state"], retrieved_at=_utc(meta["updated"]))
    except (KeyError, OSError, ValueError, TypeError, OverflowError, AttributeError):
        pass
    return result


class PublicProvider:
    """Trusted host binding only. No transports are installed by this module."""
    def __init__(self, name, host, read, *, clock=time.time):
        self.name = _text(name, 80)
        _require(isinstance(host, str) and re.fullmatch(r"[a-z0-9.-]{1,253}", host))
        _require(callable(read) and callable(clock))
        self.host, self.read, self.clock = host, read, clock
        self._calls, self._lock = [], Lock()

    def _reserve(self):
        with self._lock:
            now = self.clock()
            self._calls = [t for t in self._calls if now - t < 86400]
            if len(self._calls) >= 40 or sum(now - t < 600 for t in self._calls) >= 15:
                return False
            self._calls.append(now)
            return True

    def _record(self, row):
        _require(type(row) is dict and row.keys() == {"id", "title", "url"})
        identity = _text(row["id"], 128)
        _require(re.fullmatch(r"[A-Za-z0-9_-]+", identity))
        url = _text(row["url"], 1024)
        link = urlsplit(url)
        _require(link.scheme == "https" and link.netloc == self.host and not link.query
                 and not link.fragment and not re.search(r"[\s\\]", url))
        return dict(id=identity, title=_text(row["title"], 500), url=url)


def live_search(args, provider=None):
    """One approved read, no retries, exports or fallback to workspace content."""
    _require(type(args) is dict and args.keys() <= {"query", "approved", "limit"})
    cap = _limit(args)
    _require(type(args.get("approved", False)) is bool)
    _require(provider is None or type(provider) is PublicProvider)
    result = dict(provider=provider.name if provider else None, status="disabled",
                  as_of="unknown", retrieved_at=None, items=[], evidence=[])
    if provider is None or args.get("approved") is not True:
        return result
    query = _text(args.get("query"), 128)
    if not provider._reserve():
        return dict(result, status="rate_limited")
    try:
        source = provider.read(query=query, limit=cap, timeout=5)
        _require(not isinstance(source, (dict, str, bytes)))
        records = [provider._record(row) for row in islice(source, cap)]
        refs = [row["id"] for row in records]
        _require(len(refs) == len(set(refs)))
        timestamp = _utc(provider.clock())
    except (OSError, RuntimeError):
        return dict(result, status="outage")
    except (TypeError, ValueError, KeyError, OverflowError):
        return dict(result, status="invalid_response")
    return dict(result, status="ok", as_of=timestamp[:10], retrieved_at=timestamp,
                items=records, evidence=refs)
