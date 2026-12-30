from fractions import Fraction as F
from io import StringIO
import csv
import unittest

from tools import economics_v31 as model


class CommercialEconomics(unittest.TestCase):
    def test_recurring_top_line_and_partial_refund_allowance(self):
        r = model.scenario(100, "typical")
        self.assertEqual((r["mrr"], r["arr"], r["net_sales"]), (6400, 76800, 6272))
        self.assertEqual((r["payments"], r["data"], r["support"]), (370, 150, 450))
        self.assertEqual(model.scenario(100, "typical", annual=True)["arr"], 64000)
        self.assertEqual(model.scenario(100, "typical", route="StripeUS")["payments"], F("260.40"))

    def test_cap_and_storage_pressure(self):
        at_cap = model.scenario(10000, "typical")
        self.assertEqual(at_cap["posts"], 3_000_000)
        self.assertFalse(at_cap["post_cap_exceeded"])
        self.assertTrue(model.scenario(100000, "typical")["post_cap_exceeded"])
        unit = model.workload(model.PLANS[-1], model.LOADS["maximum"])
        self.assertEqual(unit["storage_limited_tracks"], 55)
        self.assertEqual(unit["lookups_left_if_daily"], 1200)
        self.assertEqual(unit["research"], 45000)

    def test_round_up_to_sustainable_cent(self):
        for r in model.rows():
            self.assertEqual(r["cogs"], sum(r[key] for key in model.COSTS) + model.FIXED)
            self.assertEqual(r["gross_profit"] + r["cogs"], r["net_sales"])
            rate, flat = model.RATES[r["rate_card"]]
            fee_floor = r["accounts"] * flat / (12 if r["annual"] else 1)
            fixed_cost = r["cogs"] - r["payments"] + fee_floor
            weight = r["net_sales"] / r["mrr"]
            def surplus(price):
                billed = price * r["accounts"] * (F(10, 12) if r["annual"] else 1)
                return billed * ((1 - model.TARGET_MARGIN) * weight - rate) - fixed_cost
            self.assertGreaterEqual(surplus(r["floor_list_usd"]), 0)
            self.assertLess(surplus(r["floor_list_usd"] - F(".01")), 0)

    def test_full_load_and_alternative_ceilings(self):
        r = model.scenario(100, "maximum")
        self.assertIsNone(r["max_posts_each"])
        self.assertIsNone(r["max_ai_jobs_each"])
        self.assertLess(r["gross_profit"], 0)
        base = model.scenario(100, "typical")
        self.assertGreater(model.scenario(100, "retry_20pct")["retries"], base["retries"])
        self.assertEqual(model.scenario(100, "ten_posts")["data"], 10 * base["data"])
        self.assertEqual(model.scenario(100, "support_double")["support"], 2 * base["support"])

    def test_report_and_invalid_inputs(self):
        stream = StringIO()
        model.report(stream)
        rows = list(csv.DictReader(StringIO(stream.getvalue())))
        self.assertEqual(len(rows), 65)
        self.assertEqual({int(r["accounts"]) for r in rows}, set(model.SIZES))
        for invalid in (0, 7, 10.0, True):
            with self.assertRaises(ValueError):
                model.scenario(invalid, "typical")
        with self.assertRaises(ValueError):
            model.scenario(100, "heavy", tier="unknown")
