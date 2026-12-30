import sqlite3
import unittest
from contextlib import closing
from fractions import Fraction
from itertools import groupby
from statistics import median

from native import metrics as m


class DailyMetrics(unittest.TestCase):
    def test_exact_randomized_groups(self):
        count = 0
        for batch in m.cases():
            expected = []
            for _, series in groupby(batch, lambda row:row[0]):
                history = []
                for _, day in groupby(series, lambda row:row[1]):
                    values = [Fraction(row[2]) for row in day]
                    baseline = median(history[-12:]) if len(history) >= 3 else None
                    for v in values:
                        if baseline is None:
                            expected.append(0)
                        elif baseline == 0:
                            expected.append(1)
                        else:
                            expected.append(int(16*baseline)+2+int(v >= 3*baseline))
                    history.append(median(values))
            self.assertEqual(m.reference(batch), expected)
            count += 1
        self.assertGreater(count, 500)

    def test_invalid_inputs(self):
        for rows in m.invalid_cases():
            with self.subTest(rows=rows):
                with self.assertRaises(ValueError):
                    m.reference(rows)
        for value in (-1, True, 2**64):
            with self.assertRaises(ValueError):
                m.packed([(1, 1, value)])

    def test_fixed_horizon_matches_application(self):
        batch = [m.event(i) for i in range(1000)]
        words = m.crosscheck(batch)
        self.assertEqual(len(words), 1000)
        self.assertEqual(sum((w & 3) == 3 for w in words), 40)
        self.assertEqual(len(m.packed([m.point(r) for r in batch])), 1000)

    def test_ledger_and_digest(self):
        with closing(sqlite3.connect(":memory:")) as conn:
            m.ledger.init(conn)
            events = [m.event(i) for i in range(100)]
            result = m.ledger.ingest(conn, dict(schema="flowstack/2", observations=events))
            self.assertEqual(result["accepted"], 100)
            first = m.stream(conn, m.reference)
            self.assertEqual((first["records"], first["spikes"]), (100,4))
            self.assertEqual(m.stream(conn, m.reference)["output_sha256"], first["output_sha256"])
            def change(rows):
                words = m.reference(rows)
                words[12] += 4
                return words
            self.assertNotEqual(m.stream(conn, change)["output_sha256"], first["output_sha256"])

    def test_nearest_rank_p95(self):
        values = [{k:i for k in ("cold_ms","end_to_end_ms","peak_rss_bytes","scoring_ms","rows_per_second")}
                  for i in (5,3,1,2,4)]
        self.assertEqual(m.summarize(values)["end_to_end_ms"], {"p50":3, "p95":5})


if __name__ == "__main__":
    unittest.main()
