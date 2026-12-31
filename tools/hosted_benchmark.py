"""Offline differential for one hosted briefing projection per workspace."""
import argparse
from contextlib import closing
import hashlib
import json
import math
from pathlib import Path
import platform
import sqlite3
import statistics
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from native.bench import peak_rss
from tools.economics import MIX, PLANS


CLOCK = 2_000_000_000
TARGETS = tuple(p.targets for p, n in zip(PLANS, MIX) for _ in range(n))
SCHEMA = """
PRAGMA temp_store=MEMORY;
CREATE TABLE monitor(ws INTEGER, id INTEGER, hours INTEGER, PRIMARY KEY(ws,id)) WITHOUT ROWID;
CREATE TABLE scan(ws INTEGER, id INTEGER, seq INTEGER, fetched INTEGER, outcome TEXT,
                  PRIMARY KEY(ws,id,seq)) WITHOUT ROWID;
CREATE TABLE point(ws INTEGER, id INTEGER, day INTEGER, value INTEGER, ref TEXT,
                   expires INTEGER, PRIMARY KEY(ws,id,day)) WITHOUT ROWID;
"""
# A global monitor id must never be the only tenant boundary.
PROJECT = """
SELECT m.id, b.day, b.value, b.ref, a.day, a.value, a.ref,
       a.value - b.value, s.fetched
FROM monitor m
LEFT JOIN scan s ON s.ws=m.ws AND s.id=m.id AND s.seq=(
    SELECT max(r.seq) FROM scan r WHERE r.ws=m.ws AND r.id=m.id
) AND s.outcome='ok' AND s.fetched >= :clock-(m.hours+6)*3600
LEFT JOIN point a ON s.seq IS NOT NULL AND a.ws=m.ws AND a.id=m.id AND a.day=(
    SELECT max(p.day) FROM point p WHERE p.ws=m.ws AND p.id=m.id AND p.expires>:clock
)
LEFT JOIN point b ON b.ws=m.ws AND b.id=m.id AND b.day=a.day-1 AND b.expires>:clock
WHERE m.ws=:ws ORDER BY m.id
"""


def reference(db, ws):
    """Translate the per-monitor reads and branching in saas.jobs.delta."""
    monitors = db.execute("SELECT id,hours FROM monitor WHERE ws=? ORDER BY id", (ws,))
    for mid, hours in monitors:
        last = db.execute(
            "SELECT outcome,fetched FROM scan WHERE ws=? AND id=? ORDER BY seq DESC LIMIT 1",
            (ws, mid)).fetchone()
        if not last or last[0] != "ok" or CLOCK - last[1] > (hours + 6) * 3600:
            yield mid, None
            continue
        rows = db.execute(
            "SELECT day,value,ref FROM point WHERE ws=? AND id=? AND expires>? "
            "ORDER BY day DESC LIMIT 2", (ws, mid, CLOCK)).fetchall()
        if len(rows) < 2 or rows[0][0] - rows[1][0] != 1:
            yield mid, None
            continue
        a, b = rows
        yield mid, (*b, *a, a[1] - b[1], last[1])


def projected(db, ws):
    """Execute the historical comparison in SQLite's native query engine."""
    for row in db.execute(PROJECT, {"ws": ws, "clock": CLOCK}):
        yield row[0], None if row[1] is None else row[1:]


def populate(db, accounts, days):
    db.executescript(SCHEMA)
    rows = valid = monitors = 0
    for ws in range(accounts):
        for mid in range(TARGETS[ws % len(TARGETS)]):
            monitors += 1
            case = (ws + mid) % 12
            hours = (24, 48, 168)[mid % 3]
            db.execute("INSERT INTO monitor VALUES(?,?,?)", (ws, mid, hours))
            boundary = CLOCK - (hours + 6) * 3600
            if case != 0:
                latest = boundary - 1 if case == 1 else boundary if case == 2 else CLOCK - 30
                outcome = {3: "failed", 4: "empty"}.get(case, "ok")
                db.executemany("INSERT INTO scan VALUES(?,?,?,?,?)", [
                    (ws, mid, 1, CLOCK - 5, "ok"), (ws, mid, 2, latest, outcome)])
            points = []
            for day in range(1, days + 1):
                if (case == 5 and day == days - 1) or (case == 6 and day != days):
                    continue
                expired = ((case == 7 and day == days) or
                           (case == 8 and day == days - 1) or case == 9)
                value = ws * 101 + day * 5 + mid
                if case == 10:
                    value = (2**53 - 1) if day != days else 0
                if case == 11:
                    value = 0
                points.append((ws, mid, day, value, f"{ws}/{mid}/{day}", CLOCK + int(not expired)))
            db.executemany("INSERT INTO point VALUES(?,?,?,?,?,?)", points)
            rows += len(points)
            valid += case in (2, 7, 10, 11)
    db.commit()
    return {"workspaces": accounts, "monitors": monitors, "points": rows, "eligible": valid}


def check(db, size):
    count = 0
    statements = [0]

    def tally(sql):
        if sql.lstrip().startswith("SELECT"):
            statements[0] += 1

    db.set_trace_callback(tally)
    totals = [0, 0]
    try:
        for ws in range(size["workspaces"]):
            methods = []
            for i, fn in enumerate((reference, projected)):
                statements[0] = 0
                methods.append(list(fn(db, ws)))
                totals[i] += statements[0]
            if methods[0] != methods[1] or len(methods[0]) != TARGETS[ws % len(TARGETS)]:
                raise AssertionError(f"projection mismatch at workspace {ws}")
            for mid, pair in methods[0]:
                case = (ws + mid) % 12
                if (pair is not None) != (case in (2, 7, 10, 11)):
                    raise AssertionError("freshness or consecutive day mismatch")
                if pair:
                    count += 1
                    expected = {10: 1 - 2**53, 11: 0}.get(case, 5)
                    if (pair[6] != expected or pair[2] != f"{ws}/{mid}/{pair[0]}"
                            or pair[5] != f"{ws}/{mid}/{pair[3]}"):
                        raise AssertionError("wrong delta or tenant reference")
        if (count != size["eligible"] or totals[1] != size["workspaces"]
                or list(projected(db, size["workspaces"]))):
            raise AssertionError("wrong result or query count")
    finally:
        db.set_trace_callback(None)
    return totals


def digest(db, accounts, fn):
    out = hashlib.sha256()
    for ws in range(accounts):
        record = [ws, list(fn(db, ws))]
        out.update(json.dumps(record, separators=(",", ":")).encode() + b"\n")
    return out.hexdigest()


def cpu_seconds(job, expected):
    # Sample long enough to reduce effects of coarse process clocks.
    started, cpu = time.perf_counter(), time.process_time()
    jobs = 0
    while jobs < 1 or time.perf_counter() - started < 0.5:
        if job() != expected:
            raise AssertionError("output changed during sustained run")
        jobs += 1
    return (time.process_time() - cpu) / jobs, jobs


def benchmark(accounts, days, trials, monthly_runs, rate):
    if (accounts not in (10, 100, 1000, 10000) or not 3 <= days <= 30
            or accounts * sum(TARGETS) // len(TARGETS) * days > 1_000_000
            or not 3 <= trials <= 50 or not 1 <= monthly_runs <= 10000
            or (rate is not None and not 0 <= rate <= 10000)):
        raise ValueError("invalid inputs or over one million potential points")
    with closing(sqlite3.connect(":memory:")) as db:
        start = time.perf_counter()
        size = populate(db, accounts, days)
        size["setup_ms"] = (time.perf_counter() - start) * 1000
        reads = check(db, size)
        jobs = {"python": lambda: digest(db, accounts, reference),
                "sqlite": lambda: digest(db, accounts, projected)}
        expected = jobs["python"]()
        timings = {name: [] for name in jobs}
        for i in range(trials):
            for name in (reversed(jobs) if i % 2 else jobs):
                t0 = time.perf_counter_ns()
                result = jobs[name]()
                elapsed = (time.perf_counter_ns() - t0) / 1e6
                if result != expected:
                    raise AssertionError("timed result differs from Python")
                timings[name].append(elapsed)
        methods = {}
        for (name, job), count in zip(jobs.items(), reads):
            samples = timings[name]
            p50 = statistics.median(samples)
            cpu, repeats = cpu_seconds(job, expected)
            methods[name] = {
                "wall_ms": samples, "p50_ms": p50,
                "p95_ms": sorted(samples)[math.ceil(0.95 * trials) - 1],
                "monitors_per_second": size["monitors"] * 1000 / p50,
                "queries": count, "process_seconds_per_run": cpu, "cpu_repeats": repeats,
            }
        diff = methods["python"]["process_seconds_per_run"] - methods["sqlite"]["process_seconds_per_run"]
        hours = diff * monthly_runs / 3600
        return dict(**size, days=days, methods=methods, output_sha256=expected,
                    lifetime_peak_rss_bytes=peak_rss(), monthly_runs=monthly_runs,
                    modeled_cpu_hours_difference=hours, assumed_usd_per_cpu_hour=rate,
                    modeled_usd_difference=hours * rate if rate is not None else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--accounts", type=int, nargs="+", default=[10, 100, 1000])
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--trials", type=int, default=10)
    parser.add_argument("--monthly-runs", type=int, default=30)
    parser.add_argument("--usd-per-cpu-hour", type=float)
    args = parser.parse_args()
    data = [benchmark(n, args.days, args.trials, args.monthly_runs, args.usd_per_cpu_hour)
            for n in args.accounts]
    print(json.dumps(dict(python=platform.python_version(), sqlite=sqlite3.sqlite_version,
                          synthetic=True, trials=args.trials, results=data), indent=2))


if __name__ == "__main__":
    main()
