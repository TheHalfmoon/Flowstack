import datetime as dt
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import adapter as app


def example(index, views, offset=24):
    start = dt.datetime(2025, 1, 1, 1, tzinfo=dt.timezone.utc)+dt.timedelta(days=index)
    url = f"https://demo.example/{index}"
    return dict(id=str(index), platform="Fixture", account="example", brand="علامة",
                published_at=start.isoformat(), observed_at=(start+dt.timedelta(hours=offset)).isoformat(),
                kind="video", views=views, source=url, url=url, hook="كيف؟", format="short", topic="market")

def payload(events):
    return json.dumps({"schema":"flowstack/2","observations":events}).encode()


class AdapterTests(unittest.TestCase):
    def test_evidence_tables_match_published_metrics(self):
        root = app.ROOT/"docs/flowstack/v2/providers"
        for label in ("synthetic","chart"):
            folder = root/label
            meta = json.loads((folder/"result.json").read_text(encoding="utf8"))
            for name, sha in meta["sha256"].items():
                self.assertEqual(hashlib.sha256((folder/name).read_bytes()).hexdigest(),sha)
            for method in ("candidate","comparator"):
                scores = app.provided.evaluate(folder/"labels.csv",folder/(method+".csv"))
                self.assertEqual(scores, {k:meta[method][k] for k in scores})
                self.assertEqual(2*scores["fp"]+scores["fn"],meta[method]["weighted_cost"])
            self.assertEqual(meta["product_accuracy"],"INCONCLUSIVE")

    def test_seeded_negatives_and_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            result = app.report(Path(directory), *app.synthetic())
            self.assertEqual([result["candidate"][k] for k in ("tp","tn","fp","fn")], [24,175,0,1])
            self.assertEqual(result["comparator"]["tp"],22)
            self.assertEqual(result["product_accuracy"],"INCONCLUSIVE")
            data = json.loads((Path(directory)/"result.json").read_text(encoding="utf8"))
            self.assertEqual(len(data["candidate"]["missed_ids"]),1)

    def test_first_measurement_and_reordered(self):
        sample = [example(i,100) for i in range(7)]
        sample += [example(7,300),example(7,3,25),example(8,299),example(9,299)]
        sample.extend([example(7,500,23),example(8,500,48)])
        cases, excluded, meta = app.post_cases(payload(sample))
        self.assertEqual((len(cases),len(excluded)), (3,7))
        ref = app.ledger.reference(app.ledger.normalize(example(7,300)))
        self.assertEqual(cases[ref],dict(candidate=1,comparator=1))
        self.assertEqual(meta["unavailable_rows"],dict(outside_horizon=2, additional_same_age_observation=1))
        self.assertEqual((cases, excluded, meta["heldout_from"]),
                         (*app.post_cases(payload(sample[::-1]))[:2],"2025-01-08"))
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                app.report(Path(folder),cases,{ref:1},excluded,meta,primary=True)
            info=app.report(Path(folder),cases,None,excluded,meta,primary=True)
            self.assertEqual(info["product_accuracy"],"INCONCLUSIVE")

    def test_conflict_and_invalid_cohort(self):
        base = [example(i,100) for i in range(10)]
        for event in [example(1,99),dict(example(10,120),platform="other"),dict(example(10,2),kind="ad")]:
            with self.assertRaises(ValueError):
                app.post_cases(payload(base+[event]))

    def test_chart_target_and_negative(self):
        rows=[]
        for channel in range(2):
            for i in range(12):
                published=dt.date(2020,1,1)+dt.timedelta(days=i)
                code=f"{channel}{i}"
                for age in ((1,4) if channel==0 else (1,)):
                    rows.append([code,str(published+dt.timedelta(days=age)),str(channel),
                                 str(published)+"T12:00:00Z",100])
        daily=app.connectors.daily_rows(dict(rows=rows))
        cases,excluded=app.daily_candidate(daily,"2020-01-09",target_day=lambda r:{"one"},minimum=2)
        self.assertEqual(cases,{})
        self.assertEqual(sum(s=="target_chart_incomplete" for s in excluded.values()),8)
        self.assertEqual(len(set(x["id"] for x in daily)),24)


if __name__ == "__main__":
    unittest.main()
