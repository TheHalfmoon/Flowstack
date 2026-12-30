"""FS09 experiment. Read a synthetic, ordered SQLite cohort and digest every scored ID."""
import argparse
from collections import deque
from contextlib import closing
import ctypes as ct
from datetime import date, timedelta
import hashlib
from itertools import groupby
import json
import math
import os
from pathlib import Path
import platform
import random
import sqlite3
import statistics
import struct
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ledger
import media
from native.bench import peak_rss

MAX = 2**53 - 1
BATCH = 10000
METHODS = ("python", "c", "cpp", "rust")
SUFFIX = {"win32":".dll", "darwin":".dylib"}.get(sys.platform, ".so")


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


class Point(ct.Structure):
    _fields_ = [("cohort", ct.c_uint32), ("day", ct.c_uint32), ("views", ct.c_uint64)]


def packed(rows):
    for row in rows:
        check(len(row) == 3 and all(type(v) is int for v in row), "integer columns required")
        check(0 <= row[0] < 2**32 and 0 <= row[1] < 2**32 and 0 <= row[2] < 2**64,
              "argument outside ABI range")
    return (Point * len(rows))(*(Point(*row) for row in rows))


def reference(rows):
    """Independent grouping, using the product's exact arithmetic."""
    prev = None
    for row in rows:
        check(len(row) == 3 and all(type(v) is int for v in row), "integer columns required")
        group, day, views = row
        check(0 <= group < 2**32 and 1 <= day <= date.max.toordinal() and 0 <= views <= MAX,
              "argument outside scoring range")
        check(prev is None or prev <= row, "input order")
        prev = row
    output = []
    for _, group in groupby(rows, key=lambda r: r[0]):
        history = deque(maxlen=12)
        for _, points in groupby(group, key=lambda r: r[1]):
            views = [r[2] for r in points]
            q = ledger.exact_median_twice(history) if len(history) >= 3 else None
            for v in views:
                if q is None:
                    output.append(0)
                elif q == 0:
                    output.append(1)
                else:
                    output.append(4*q + 2 + int(4*v >= 3*q))
            history.append(ledger.exact_median_twice(views))
    return output


def bind(folder, method):
    check(method in METHODS, "unknown backend")
    if method == "python":
        return reference
    check(ct.sizeof(Point) == 16 and Point.views.offset == 8, "incompatible ABI")
    lib = ct.CDLL(str((folder / ("daily_" + method + SUFFIX)).resolve()))
    fn = lib.fs_daily
    fn.argtypes = [ct.POINTER(Point), ct.c_size_t, ct.POINTER(ct.c_uint64)]
    fn.restype = ct.c_int

    def run(rows):
        data = packed(rows)
        output = (ct.c_uint64 * len(rows))()
        status = fn(data, len(rows), output)
        if status:
            check(not any(output), "partial native output after rejection")
            raise ValueError("native rejected batch, code " + str(status))
        return list(output)

    check(fn(None, 0, None) == 0 and fn(None, 1, None) == 3, "bad null buffer guard")
    return run


def cases():
    yield []
    yield [(0, 1, 0)]
    yield [(1, i, 0) for i in range(1, 5)]
    yield [(1, i, MAX) for i in range(1, 21)]
    # The first threshold falls between two consecutive integral view counts.
    value = 2251799813685249
    yield [(1, day, value+j) for day in range(1, 4) for j in (0, 1)] + [
        (1, 4, 3*value+1), (1, 4, 3*value+2)]
    yield [(0, 1, 9)] * 2049 + [(0, 2, 8)] * 2048 + [(0, 3, 7), (0, 4, 24)]
    yield [(2**32-1, date.max.toordinal(), MAX)]
    rng = random.Random(7301)
    for _ in range(512):
        rows = []
        for group in range(rng.randint(1, 4)):
            for day in range(1, rng.randint(3, 32)):
                for _ in range(rng.randint(0, 5)):
                    rows.append((group, day, rng.choice((0, 1, 99, MAX, rng.randrange(MAX)))))
        yield sorted(rows)


def invalid_cases():
    return [[(0, 0, 0)], [(1, 3652060, 1)], [(0, 1, MAX+1)], [(0, 1, -1)],
            [(0, 1, True)], [(-1, 2, 3)], [(2**32, 1, 1)], [(0, 1, 2**64)],
            [(1, 1, 0), (0, 1, 0)], [(1, 2, 0), (1, 1, 0)], [(1, 1, 4), (1, 1, 3)],
            [(1, i, 3) for i in range(1, 6)] + [(1, 5, 0)]]


def rejected(function, *args):
    try:
        function(*args)
    except ValueError as exc:
        if str(exc).startswith("partial native"):
            raise
        return
    raise AssertionError("accepted invalid input")


def differential(folder):
    daily = {m: bind(folder, m) for m in METHODS}
    valid = rows = 0
    for i, batch in enumerate(cases()):
        expected = reference(batch)
        for name in METHODS[1:]:
            check(daily[name](batch) == expected, f"{name} daily case {i}")
        valid += 1
        rows += len(batch)
    for batch in invalid_cases():
        for fn in daily.values():
            rejected(fn, batch)
    # The existing pixel kernel has a byte contract, independent of language.
    fns = [media.load_native(folder / ("delta_" + m + SUFFIX)) for m in METHODS[1:]]
    rng = random.Random(9001)
    pairs = [(rng.randbytes(n), rng.randbytes(n)) for n in range(321)]
    pairs.extend((s, s[::-1]) for s in ["اختبار".encode(), "Store منتج".encode(), b"\x00\xff\x80"])
    pairs.extend((b"\0"*n, b"\xff"*n) for n in (2048, 65535, 65536, 65537))
    for left, right in pairs:
        expected = media.delta(left, right)
        for fn in fns:
            check(fn(left, right) == expected, "frame mismatch")
            rejected(fn, left, right+b"!")
    return dict(daily_cases=valid, daily_rows=rows, rejected=len(invalid_cases()),
                extra_frame_pairs=len(pairs), rejected_frame_lengths=len(pairs),
                backends=list(METHODS[1:]), exact=True)


def event(i):
    # Each 50-event account fits one batch. One snapshot per item, exactly 24 h old.
    account, offset = divmod(i, 50)
    index, slot = divmod(offset, 2)
    pub = date(2025, 1, 1) + timedelta(days=index)
    link = "https://bench.example/" + str(i)
    return dict(platform="Synthetic", account=f"desk-{account}", id=str(i),
                brand="اختبار" if account % 2 else "Flowstack", kind="video",
                topic="Coffee قهوة", format="demo", hook="كيف؟" if slot else "Test",
                published_at=str(pub)+"T12:00:00Z", observed_at=str(pub+timedelta(days=1))+"T12:00:00Z",
                views=(4000 if index == 24 else 1000) + slot, source=link, url=link)


def point(x):
    return (int(x["account"][5:]), date.fromisoformat(x["published_at"][:10]).toordinal(), x["views"])


def crosscheck(events):
    # Compare to the unmodified production projection, including observation identities.
    scored = {r["raw_id"]:r for r in ledger.project(events)}
    expected = []
    for x in events:
        r = scored[x["id"]]
        check(r["id"] == ledger.reference(x), "reference drift")
        q = r["baseline_quarters"]
        expected.append(0 if q is None else 1 if q == 0 else 4*q + 2 + int(r["outlier"]))
    check(expected == reference([point(x) for x in events]), "projection drift")
    return expected


def prepare(db, count, folder):
    check(count % 50 == 0, "incomplete account")
    with closing(sqlite3.connect(db)) as conn, conn:
        ledger.init(conn)
        for start in range(0, count, BATCH):
            rows = [event(i) for i in range(start, min(start+BATCH, count))]
            if start == 0:
                sample = rows[:1000]
                expected = crosscheck(sample)
                for name in METHODS[1:]:
                    check(bind(folder, name)([point(x) for x in sample]) == expected,
                          f"{name} does not match ledger.project")
            result = ledger.ingest(conn, {"schema":"flowstack/2","observations":rows})
            check(result["accepted"] == len(rows) and not result["rejected"], "fixture import")
            conn.commit()


def stream(conn, fn):
    cursor = conn.execute("SELECT ref,event FROM observations ORDER BY rowid")
    seconds = 0
    records = spikes = 0
    digest = hashlib.sha256()
    last_account = None
    while batch := cursor.fetchmany(BATCH):
        points = [point(json.loads(raw)) for _,raw in batch]
        check(last_account is None or points[0][0] > last_account, "split cohort")
        last_account = points[-1][0]
        start = time.perf_counter()
        output = fn(points)
        seconds += time.perf_counter() - start
        check(len(output) == len(batch), "output length")
        for (ref, _), value in zip(batch, output):
            digest.update(ref.encode("ascii"))
            digest.update(struct.pack("<Q", value))
            spikes += (value & 3) == 3
        records += len(output)
    check(records > 0 and spikes == records//25, "wrong planted spike count")
    return dict(records=records, spikes=spikes, output_sha256=digest.hexdigest(), scoring_ms=1000*seconds)

def worker(path, folder, name, tick):
    fn = bind(folder, name)
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as conn:
        ready = time.perf_counter()
        result = stream(conn, fn)
    end = time.perf_counter()
    result.update(cold_ms=1000*(ready-tick), end_to_end_ms=1000*(end-tick),
                  peak_rss_bytes=peak_rss(), rows_per_second=result["records"]/(end-tick))
    print(json.dumps(result))


def summarize(values):
    summary = {}
    for field in ("cold_ms", "end_to_end_ms", "peak_rss_bytes", "scoring_ms", "rows_per_second"):
        sorted_values = sorted(v[field] for v in values)
        summary[field] = dict(p50=statistics.median(sorted_values),
                              p95=sorted_values[math.ceil(.95*len(values))-1])
    return summary


def measure(args, db, size):
    start = time.perf_counter()
    prepare(db, size, args.libs)
    setup_ms = 1000*(time.perf_counter()-start)
    jobs = {k:[] for k in METHODS}
    reference_hash = None
    for i in range(args.trials):
        first = i % len(METHODS)
        for name in METHODS[first:]+METHODS[:first]:
            command = [sys.executable, "-B", "-X", "utf8", str(Path(__file__).resolve()),
                       "--libs", str(args.libs), "--worker", name, "--database", str(db)]
            raw = subprocess.check_output(command+["--tick", str(time.perf_counter())])
            result = json.loads(raw)
            check(result["records"] == size, "wrong row count")
            if reference_hash is None:
                reference_hash = result["output_sha256"]
            check(result["output_sha256"] == reference_hash, "full workload differential failed")
            jobs[name].append(result)
        print(size, i+1, "complete", flush=True)
    summaries = {k:summarize(r) for k,r in jobs.items()}
    py = summaries["python"]["end_to_end_ms"]["p95"]
    for summary in summaries.values():
        summary["p95_gain"] = 1 - summary["end_to_end_ms"]["p95"]/py
    return dict(preparation_ms=setup_ms, db_bytes=db.stat().st_size, output_sha256=reference_hash,
                projection_oracle_rows=min(1000, size), summaries=summaries, trials=jobs)


def provenance(libs):
    """Fingerprint both differentials and the build recipe containing compiler flags."""
    sources = [ROOT / name for name in ("ledger.py", "engine.py", "media.py", "native/build.py",
                                       "native/bench.py", "native/metrics.py")]
    for kernel in ("daily", "delta"):
        sources += [ROOT / "native" / f"{kernel}.{ext}" for ext in ("c", "cpp", "rs")]
        sources += [libs / f"{kernel}_{method}{SUFFIX}" for method in METHODS[1:]]
    compilers = {}
    for tool in ("gcc", "g++", "rustc"):
        output = subprocess.check_output([tool, "--version"], text=True, errors="replace")
        compilers[tool] = output.splitlines()[0]
    return dict(sha=os.environ.get("GITHUB_SHA"),
                source_head_sha=os.environ.get("FLOWSTACK_HEAD_SHA"),
                runner_image=os.environ.get("ImageOS"), image_version=os.environ.get("ImageVersion"),
                system=platform.system(), machine=platform.machine(), os_release=platform.release(),
                python=platform.python_version(), sqlite=sqlite3.sqlite_version,
                compilers=compilers, batch_rows=BATCH,
                file_sha256={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sources})


def verify_reports(folder, *, scale=False):
    """Require every expected artifact and complete trials before the CI upload."""
    root = Path(folder)
    if not scale:
        frame = json.loads((root / "kernel.json").read_bytes())
        for name in METHODS:
            record = frame["methods"][name]
            check(record["exact"] is True and record["kernel"]["iterations"] > 0,
                  "missing frame results for " + name)
    report = json.loads((root / ("daily1m.json" if scale else "daily.json")).read_bytes())
    check(report["sha"] == os.environ.get("GITHUB_SHA") and
          report["source_head_sha"] == os.environ.get("FLOWSTACK_HEAD_SHA"), "wrong revision")
    check(report["differential"]["exact"] is True and report["trials"] == 5,
          "incomplete daily differential")
    for size in ((1000000,) if scale else (1000, 10000, 100000)):
        measurement = report["sizes"][str(size)]
        for name in METHODS:
            trials = measurement["trials"][name]
            check(len(trials) == report["trials"] and
                  all(t["records"] == size and t["output_sha256"] == measurement["output_sha256"]
                      for t in trials), f"incomplete daily results for {name} at {size}")
    print("Verified native evidence for", report["sha"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--libs", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--scratch", type=Path)
    parser.add_argument("--sizes", nargs="+", type=int, default=[1000, 10000, 100000],
                        choices=(1000, 10000, 100000, 1000000))
    parser.add_argument("--trials", type=int, default=5)
    parser.add_argument("--worker", choices=METHODS, help=argparse.SUPPRESS)
    parser.add_argument("--database", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--tick", type=float, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        return worker(args.database, args.libs, args.worker, args.tick)
    if args.output is None or args.scratch is None or args.trials < 1:
        parser.error("choose output, scratch and a positive trial count")
    args.scratch.mkdir(parents=True, exist_ok=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    report = dict(**provenance(args.libs), differential=differential(args.libs),
                  trials=args.trials, adoption="HOLD", sizes={})
    for size in args.sizes:
        with tempfile.TemporaryDirectory(dir=args.scratch) as tmp:
            report["sizes"][str(size)] = measure(args, Path(tmp)/"history.db", size)
        args.output.write_text(json.dumps(report, indent=2)+"\n", encoding="utf8")
        print(json.dumps(report["sizes"][str(size)]["summaries"]), flush=True)


if __name__ == "__main__":
    main()
