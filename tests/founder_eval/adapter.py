"""Run locked daily and age-matched comparisons through the supplied evaluator."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timedelta
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import statistics
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
import connectors
import engine
import ledger

def load(path):
    spec = importlib.util.spec_from_file_location("isolated_" + path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

provided = load(HERE / "evaluate.py")
seeded = load(ROOT / "tests/evaluate.py")

def daily_candidate(rows, split, *, case_id=lambda row: row["id"], target_day=None, minimum=100):
    scored = engine.enrich(rows)
    return select(scored, split, case_id=case_id, target_day=target_day, minimum=minimum)

def select(scored, split, *, case_id=lambda row: row["id"], target_day=None, minimum=100):
    """Compute comparison from exactly the cited peers. No target values read."""
    events = {x["id"]: x for x in scored}
    if len(events) != len(scored):
        raise ValueError("Nonunique projected event")
    cases, exclusions = {}, {}
    for row in scored:
        key = case_id(row)
        if key in cases or key in exclusions:
            raise ValueError("Case collision")
        if row["date"] < split:
            exclusions[key] = "development"
            continue
        peers = defaultdict(list)
        for ref in row["peers"]:
            earlier = events[ref]
            if (earlier["date"] >= row["date"] or
                earlier.get("observed_at", "") > row.get("observed_at", "") or
                any(earlier.get(k) != row.get(k) for k in ("account", "brand", "kind", "platform", "age_day"))):
                raise ValueError("Ineligible peer")
            peers[earlier["date"]].append(Fraction(earlier["views"]))
        if len(peers) < 3:
            exclusions[key] = "less_than_three_prior_days"
            continue
        prev = statistics.median(peers[max(peers)])
        expected = statistics.median([statistics.median(xs) for xs in peers.values()])
        if not prev or not expected:
            exclusions[key] = "zero_denominator"
            continue
        if len(peers) > 12 or row["outlier"] != (row["views"] >= 3 * expected):
            raise ValueError("Application disagrees with reference")
        if target_day is not None and len(target_day(row)) < minimum:
            exclusions[key] = "target_chart_incomplete"
            continue
        cases[key] = dict(candidate=int(row["outlier"]), comparator=int(row["views"] >= 3 * prev))
    return cases, exclusions

def anon(video):
    return hashlib.sha256(("us-chart:" + video).encode()).hexdigest()[:24]

def heldout(days):
    ordered = sorted(set(days))
    if len(ordered) < 2:
        raise ValueError("Need at least two publication days")
    return ordered[len(ordered) * 7 // 10]

def chart(data):
    indexed = defaultdict(set)
    codes = set()
    for code, observed, _, when, _ in data["rows"]:
        indexed[observed].add(code)
        codes.add(code)
    rows = connectors.daily_rows(data)
    split = heldout(when[:10] for _, _, _, when, _ in data["rows"])
    def future(row):
        return indexed.get(str(date.fromisoformat(row["date"]) + timedelta(days=4)), set())
    cases, excluded = daily_candidate(rows, split, case_id=lambda r: anon(r["id"]), target_day=future)
    for code in codes.difference(x["id"] for x in rows):
        excluded[anon(code)] = "missing_next_calendar_day"
    if len(codes) != len(cases) + len(excluded):
        raise ValueError("Chart ID mismatch")
    labels = {anon(r["id"]): int(r["id"] in future(r)) for r in rows if anon(r["id"]) in cases}
    return cases, labels, excluded, dict(test="US YouTube chart retention proxy", source=data["source"],
        csv_sha256=data["csv_sha256"], source_rows=data["stats"], distinct_videos=len(codes),
        chart_dates=[min(indexed), max(indexed)], distinct_chart_days=len(indexed),
        feature_rows=len(rows), heldout_from=split, target="presence on day +4 given chart presence on day +1",
        eligibility="day-level proxy only, no timestamped observation")

def synthetic():
    rows, positives = seeded.corpus()
    split = "2026-01-25"
    cases, excluded = daily_candidate(rows, split)
    return cases, {k: int(k in positives) for k in cases}, excluded, dict(
        test="V1 seeded regression", seed=7301, heldout_from=split, source_rows=len(rows),
        target="planted positives on final day")

def post_cases(payload):
    doc = ledger.decode(payload)
    if doc.get("schema") != "flowstack/2":
        raise ValueError("Expected flowstack/2")
    selected = {}
    seen = {}
    dates = set()
    removed = Counter()
    cohort = set()
    identities = {}
    for row in doc["observations"]:
        event = ledger.normalize(row)
        if event["kind"] == "ad":
            raise ValueError("Use one measured non-ad cohort")
        cohort.add((event["platform"], event["kind"]))
        key = ledger.item_key(event)
        facts = (event["published_at"], event["brand"], event["kind"])
        if identities.setdefault(key, facts) != facts:
            raise ValueError("Inconsistent item identity")
        ref = ledger.reference(event)
        if ref in seen:
            if seen[ref] != event:
                raise ValueError("Conflicting observation")
            removed["duplicate"] += 1
            continue
        seen[ref] = event
        dates.add(event["published_at"][:10])
        age = datetime.fromisoformat(event["observed_at"].replace("Z", "+00:00")) - datetime.fromisoformat(event["published_at"].replace("Z", "+00:00"))
        if age.days != 1:
            removed["outside_horizon"] += 1
            continue
        if key in selected:
            removed["additional_same_age_observation"] += 1
            if event["observed_at"] >= selected[key]["observed_at"]:
                continue
        selected[key] = event
    if len(cohort) != 1:
        raise ValueError("Expected a single platform and kind")
    split = heldout(dates)
    cases, excluded = select(ledger.project(list(selected.values())), split)
    return cases, excluded, dict(test="first 24–48 h observations", heldout_from=split,
        source_rows=len(doc["observations"]), unavailable_rows=dict(removed),
        cohort=list(next(iter(cohort))), input_sha256=hashlib.sha256(payload).hexdigest())

def write_table(path, key, values):
    with path.open("w", encoding="utf8", newline="") as stream:
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(("case_id", key))
        w.writerows(sorted(values.items()))

def report(output, cases, labels, excluded, info, *, primary=False):
    output.mkdir(parents=True, exist_ok=True)
    def save(name, key, values):
        path = output / (name + ".csv")
        write_table(path, key, values)
        return path
    # Keep a full list of held-out exclusions. Count development rows separately.
    save("exclusions", "reason", {k:v for k,v in excluded.items() if v != "development"})
    info.update(exclusions=dict(sorted(Counter(excluded.values()).items())), eligible=len(cases),
                platform=platform.platform(), python=platform.python_version(),
                product_accuracy="INCONCLUSIVE")
    methods = ("candidate", "comparator")
    prediction_paths = {m: save(m, "prediction", {k:v[m] for k,v in cases.items()}) for m in methods}
    if labels is not None and labels.keys() != cases.keys():
        raise ValueError("Labels must exactly match eligible IDs")
    if labels is not None and labels:
        path = save("labels", "label", labels)
        for model in methods:
            results = provided.evaluate(path, prediction_paths[model])
            results["weighted_cost"] = 2 * results["fp"] + results["fn"]
            info[model] = results
        c = info["candidate"]
        npos = sum(labels.values())
        support = len(labels) >= 200 and npos >= 30 and len(labels)-npos >= 100
        info.update(positives=npos, negatives=len(labels)-npos, support_met=support)
        if primary and support and all(info[m][field] is not None for m in methods
                                       for field in ("precision", "recall", "false_positive_rate")):
            passed = (c["precision"] >= .80 and c["recall"] >= .65 and c["false_positive_rate"] <= .05
                      and c["weighted_cost"] < info["comparator"]["weighted_cost"])
            info["product_accuracy"] = "THRESHOLDS_MET_PENDING_LABEL_AUDIT" if passed else "FAIL"
    elif (output/"labels.csv").exists():
        raise ValueError("Choose a clean directory for an unlabeled run")
    info["sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in sorted(output.glob("*.csv"))}
    (output/"result.json").write_text(json.dumps(info, ensure_ascii=False, indent=2, sort_keys=True)+"\n", encoding="utf8")
    return {k:({a:b for a,b in v.items() if not a.endswith("_ids")} if k in methods else v)
            for k,v in info.items() if k!="sha256"}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("synthetic", "chart", "posts"))
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--cache", type=Path)
    p.add_argument("--observations", type=Path)
    p.add_argument("--labels", type=Path)
    opt = p.parse_args()
    if opt.mode == "synthetic":
        result = report(opt.output, *synthetic())
    elif opt.mode == "chart":
        if not opt.cache:
            p.error("--cache required")
        result = report(opt.output, *chart(connectors.Chart(opt.cache).read()))
    else:
        if not opt.observations:
            p.error("--observations required")
        cases, excluded, meta = post_cases(opt.observations.read_bytes())
        labels = provided.read(opt.labels, "label") if opt.labels else None
        result = report(opt.output, cases, labels, excluded, meta, primary=True)
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
