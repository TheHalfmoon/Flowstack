"""Optional, opt-in historical chart connector. Offline except for explicit refresh."""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import os
from pathlib import Path
import re
import tempfile
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener
import zipfile

DATASET = "https://www.kaggle.com/datasets/datasnaek/youtube-new/versions/115"
ENDPOINT = "https://api.kaggle.com/v1/datasets/download/datasnaek/youtube-new/USvideos.csv?datasetVersionNumber=115"
CSV_DIGEST = "09b4eb71295752705e472ebefeac9d2afab4177b7a818af795dea62744a48eb2"
CACHE_TTL = 86400
MAX_ZIP = 32 * 1024**2
MAX_CSV = 64 * 1024**2
MAX_VIEWS = 2**53 - 1

def check(condition, reason):
    if not condition:
        raise ValueError(reason)

class DatasetRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        check(target.scheme == "https" and target.port in (None, 443) and target.username is None
              and target.hostname in {"storage.googleapis.com", "api.kaggle.com"},
              "Unexpected dataset origin")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def fetch():
    opener = build_opener(DatasetRedirect())
    with opener.open(Request(ENDPOINT, headers={"User-Agent": "Flowstack/2.0"}), timeout=25) as response:
        packet = response.read(MAX_ZIP + 1)
    check(len(packet) <= MAX_ZIP, "Archive too large")
    with zipfile.ZipFile(io.BytesIO(packet)) as archive:
        check(archive.namelist() == ["USvideos.csv"], "Unexpected archive entries")
        check(archive.getinfo("USvideos.csv").file_size <= MAX_CSV, "Dataset too large")
        payload = archive.read("USvideos.csv")
    check(hashlib.sha256(payload).hexdigest() == CSV_DIGEST, "Dataset revision changed")
    return payload

def day(text):
    # DataSnaek encodes chart dates as two-digit year, day, month.
    check(re.fullmatch(r"[0-9]{2}\.[0-9]{2}\.[0-9]{2}", text), "Bad chart date")
    year, date, month = map(int, text.split("."))
    return dt.date(year + 2000, month, date)

def parse_chart(payload):
    """Discard every other field immediately, including titles and descriptions."""
    table = csv.DictReader(io.TextIOWrapper(io.BytesIO(payload), encoding="utf-8-sig", newline=""))
    fields = table.fieldnames or []
    check(len(set(fields)) == len(fields) and
          {"video_id", "publish_time", "channel_title", "trending_date", "views"} <= set(fields),
          "Unexpected CSV schema")
    seen, conflicts = {}, set()
    stats = dict(input_rows=0, invalid=0, duplicate=0, conflicting=0)
    # The pinned export includes non-RFC quotes in free text. Use the CSV
    # reader's default dialect and check row width and all retained fields.
    for row in table:
        stats["input_rows"] += 1
        try:
            check(None not in row and None not in row.values(), "Wrong row width")
            code, channel = row["video_id"], row["channel_title"].strip()
            check(re.fullmatch(r"[a-zA-Z0-9_-]{11}", code) and 0 < len(channel) <= 128, "Bad identifier")
            when = row["publish_time"]
            check(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z", when), "Bad time")
            posted = dt.datetime.fromisoformat(when.replace("Z", "+00:00"))
            observed = day(row["trending_date"])
            check(observed >= posted.date(), "Chart day precedes publication")
            check(re.fullmatch(r"[0-9]{1,16}", row["views"]), "Bad count")
            count = int(row["views"])
            check(count <= MAX_VIEWS, "View count too large")
        except (ValueError, TypeError):
            stats["invalid"] += 1
            continue
        key = (code, observed.isoformat())
        facts = (channel, when, count)
        if key in conflicts:
            stats["conflicting"] += 1
        elif key not in seen:
            seen[key] = facts
        elif seen[key] == facts:
            stats["duplicate"] += 1
        else:
            del seen[key]
            conflicts.add(key)
            stats["conflicting"] += 2
    check(seen, "Empty dataset")
    return dict(source=DATASET, csv_sha256=hashlib.sha256(payload).hexdigest(),
                stats=stats, rows=[[*key, *v] for key, v in sorted(seen.items())])

def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        tmp = Path(handle.name)
        try:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        except Exception:
            handle.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)

def packed(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode("utf8")

class Chart:
    """A single operator refreshes an isolated cache. Reads never refresh."""
    def __init__(self, folder, *, transport=fetch, clock=time.time):
        self.file = Path(folder) / "youtube-us-115.json"
        self.marker = Path(folder) / "youtube-us-115-status.json"
        self.transport = transport
        self.clock = clock

    def _metadata(self):
        if self.marker.is_file():
            return json.loads(self.marker.read_bytes())
        return dict(state="empty")

    def status(self):
        meta = self._metadata()
        if meta["state"] in ("empty", "deleted"):
            return meta
        if not self.file.exists() or not meta.get("sha256"):
            return {**meta, "state": "unavailable"}
        if meta["state"] != "fresh" or not 0 <= self.clock() - meta["updated"] < CACHE_TTL:
            return {**meta, "state": "stale"}
        return meta

    def read(self, allow_stale=False):
        status = self.status()
        check(status["state"] == "fresh" or (allow_stale and status["state"] == "stale"),
              "Refresh required or explicitly opt into a stale archive")
        raw = self.file.read_bytes()
        check(hashlib.sha256(raw).hexdigest() == status["sha256"], "Cache integrity error")
        return json.loads(raw)

    def refresh(self, *, approve=False):
        check(approve is True, "Explicit approval required")
        old = self._metadata()
        now = int(self.clock())
        check(now >= old.get("retry_at", 0), "Refresh cooldown in force")
        try:
            data = parse_chart(self.transport())
            check(data["csv_sha256"] == CSV_DIGEST, "Unexpected pinned CSV")
            raw = packed(data)
        except (OSError, ValueError, csv.Error, zipfile.BadZipFile, RuntimeError, EOFError) as exc:
            delay = 60
            reason = "invalid_response" if not isinstance(exc, OSError) else "outage"
            if isinstance(exc, HTTPError):
                with exc:
                    if exc.code == 429:
                        reason = "rate_limit"
                        requested = exc.headers.get("Retry-After", "")
                        delay = max(3600, int(requested)) if re.fullmatch(r"[0-9]{1,10}", requested) else 86400
            atomic(self.marker, packed({**old, "state": "failed", "failure": reason, "retry_at": now + delay}))
            return self.status()
        now = int(self.clock())
        meta = dict(state="fresh", updated=now, retry_at=now + 60, sha256=hashlib.sha256(raw).hexdigest(),
                    csv_sha256=CSV_DIGEST, records=len(data["rows"]), source=DATASET)
        atomic(self.file, raw)
        atomic(self.marker, packed(meta))
        return meta

    def delete(self, *, approve=False):
        check(approve is True, "Explicit approval required")
        # Never remove operator paths or any unrelated files. Retain the
        # cooldown and a tombstone so an older cache file alone stays unreadable.
        deadline = self._metadata().get("retry_at", 0)
        atomic(self.marker, packed(dict(state="deleted", retry_at=deadline)))
        self.file.unlink(missing_ok=True)
        return self.status()

def examples(data, limit):
    import engine
    rows = daily_rows(data)
    scored = engine.enrich(rows)
    return [dict(video=r["id"], channel=r["account"], published=r["date"], views=r["views"],
                 baseline=r["baseline"], ratio=r["lift"], citation=r["source"], peers=r["peers"])
            for r in scored if r["lift"] is not None][:limit]

def daily_rows(data):
    rows = []
    for code, observed, account, when, count in data["rows"]:
        published = dt.date.fromisoformat(when[:10])
        if dt.date.fromisoformat(observed) != published + dt.timedelta(days=1):
            continue
        rows.append(dict(id=code, brand=account, account=account, platform="YouTube US chart", kind="video",
                         date=when[:10], views=count, topic="US trending chart", format="video",
                         hook="Opening unavailable", source=DATASET))
    check(len({r["id"] for r in rows}) == len(rows), "Conflicting publication date")
    return rows

def export_profile(provider, destination, *, approve=False):
    """Explicit legacy export for one operator. Source observation times are unknown."""
    import engine
    check(approve is True, "Explicit approval required")
    check(destination is not None and destination.suffix.lower() == ".json", "Choose a new .json profile path")
    data = provider.read()
    dates = {code:observed for code, observed, _, when, _ in data["rows"]
             if dt.date.fromisoformat(observed) == dt.date.fromisoformat(when[:10])+dt.timedelta(days=1)}
    rows = daily_rows(data)
    for row in rows:
        row["visual"] = "US chart date " + dates[row["id"]] + " · observation time unavailable"
    limitation = ("Archived US chart only. Publication dates are UTC. Views come from the next chart "
                  "calendar day. Channel labels stand in for brands. Openings and creative formats "
                  "are unavailable. Disregard hook labels, format and creative conclusions. "
                  "Delete independent profiles and backups separately on withdrawal.")
    doc = engine.validate(dict(rows=rows, settings={"memory":{"source": DATASET, "coverage": limitation}}))
    raw = packed(doc)
    with destination.open("xb") as stream:
        stream.write(raw)
    return dict(mode="legacy", rows=len(rows), sha256=hashlib.sha256(raw).hexdigest(),
                output=str(destination), source=DATASET, limitations=limitation)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("refresh", "status", "leaders", "export", "delete"))
    p.add_argument("--cache", required=True, type=Path)
    p.add_argument("--approve", action="store_true", help="Allow a download, profile export or removal of this provider's cache")
    p.add_argument("--output", type=Path, help="New JSON file for explicit legacy export")
    p.add_argument("--allow-stale", action="store_true")
    p.add_argument("--limit", type=int, default=10, choices=range(1, 101), metavar="1-100")
    args = p.parse_args()
    provider = Chart(args.cache)
    try:
        if args.action in ("refresh", "delete"):
            result = getattr(provider, args.action)(approve=args.approve)
        elif args.action == "export":
            result = export_profile(provider, args.output, approve=args.approve)
        elif args.action == "leaders":
            result = dict(status=provider.status(), metric="historical, next calendar day, chart members only",
                          items=examples(provider.read(args.allow_stale), args.limit))
        else:
            result = provider.status()
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return int(args.action == "refresh" and result["state"] != "fresh")
    except (OSError, ValueError) as exc:
        p.error(str(exc))

if __name__ == "__main__":
    raise SystemExit(main())
