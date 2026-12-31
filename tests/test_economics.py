"""Accounting identities and independent examples for the planning model."""
import csv
from fractions import Fraction as F
from io import StringIO
import unittest

from tools import economics as e


class EconomicsTests(unittest.TestCase):
    def test_catalog_and_capacity(self):
        self.assertEqual(e.PLANS, (("Starter", 29, 5, 250, 1),
                                   ("Pro", 89, 20, 1000, 3),
                                   ("Scale", 199, 60, 3000, 10)))
        row = e.scenario(10, e.FULL)
        self.assertEqual((row["checks"], row["lookups"], row["calls"], row["seats"]),
                         (4500, 7500, 12000, 25))

    def test_single_starter(self):
        unit = e.unit(e.PLANS[0], e.BASE)
        self.assertEqual(unit["payment"], F("1.95"))
        self.assertEqual(unit["data"], F("0.50"))
        self.assertEqual(unit["support"], 3)
        self.assertEqual(unit["monitoring"], F("0.03"))
        self.assertEqual(unit["variable"], F("6.35955"))

    def test_renewal_and_flat_charge(self):
        row = e.scenario(10, e.CASES["annual"])
        self.assertEqual(row["arr"], 6400)
        self.assertEqual(row["payment"] * 12, 325)
        self.assertEqual(e.scenario(10)["payment"], 37)
        self.assertEqual(e.scenario(10, e.CASES["US_domestic"])["payment"], F("26.04"))
        self.assertEqual(e.scenario(10, e.CASES["international"])["payment"], F("49.80"))

    def test_mix_and_threshold(self):
        row = e.scenario(100)
        self.assertEqual(row["mrr"], 6400)
        self.assertEqual(row["gross_profit"], F("5127.175"))
        self.assertEqual(row["cost_per_target"] * 1500, row["cogs"])
        self.assertEqual(row["data_per_account"], F("1.50"))
        self.assertEqual(row["data_per_target"], F("0.10"))
        self.assertEqual(row["watch_data_per_target"], F("0.06"))
        self.assertEqual(row["operating_be"], 120)
        priced = e.BASE._replace(source=row["source_limit_usd"])
        self.assertEqual(e.scenario(100, priced)["margin_pct"], 70)

    def test_pressure(self):
        self.assertLess(e.scenario(100, e.CASES["full_annual"])["margin_pct"], 70)
        self.assertGreater(e.scenario(100, e.FULL)["margin_pct"], 70)
        self.assertIsNone(e.scenario(100, e.CASES["stress"])["operating_be"])
        self.assertIsNone(e.break_even(0, 1))
        self.assertLess(e.scenario(100, e.CASES["support_3x"])["source_limit_usd"], 0)
        self.assertEqual(e.scenario(100, e.CASES["calls_3x"])["data"], 720)

    def test_first_whole_cohort(self):
        for case in e.CASES.values():
            for mix in (e.MIX, (1, 0, 0), (0, 1, 0), (0, 0, 1)):
                size = sum(mix)
                row = e.scenario(size, case, mix)
                for be, line in (("gross_be", "gross_profit"), ("operating_be", "operating_result")):
                    count = row[be]
                    if count is None:
                        self.assertLessEqual(row["contribution"], 0)
                        continue
                    self.assertGreaterEqual(e.scenario(count, case, mix)[line], 0)
                    if count > size:
                        self.assertLess(e.scenario(count - size, case, mix)[line], 0)

    def test_invariants(self):
        for r in e.rows():
            self.assertEqual(r["arr"], r["mrr"] * 12)
            self.assertEqual(sum(r[k] for k in e.COSTS) + 30, r["cogs"])
            self.assertEqual(r["gross_profit"] + r["cogs"], r["mrr"])
            self.assertEqual(r["operating_result"], r["gross_profit"] - 6000)

    def test_reject_invalid_cohorts(self):
        for size in (0, -10, 5, 1.5):
            with self.assertRaises(ValueError):
                e.scenario(size)
        for mix in ((0, 0, 0), (6, 4, -1), (10,)):
            with self.assertRaises(ValueError):
                e.scenario(10, mix=mix)
        with self.assertRaises(ValueError):
            e.scenario(10, e.BASE._replace(use=F(2)))

    def test_csv(self):
        f = StringIO()
        e.report(f)
        rows = list(csv.DictReader(StringIO(f.getvalue())))
        self.assertEqual(len(rows), 88)
        self.assertEqual({int(r["accounts"]) for r in rows}, {10, 100, 1000, 10000, 100000})
        self.assertEqual(rows[1]["gross_profit"], "5127.18")
        self.assertEqual(rows[-1]["operating_be"], "none")
