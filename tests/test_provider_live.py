"""Offline checks of P033 and P059. All results and adapters are fictional."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import connectors
from provider_live import CAP, PublicProvider, chart_status, live_search, lookup


METHODS = {
    "get_whats_working": {"niche": "TRAVEL", "platform": "Reels"},
    "get_working_formats": {"niche": "Travel"},
    "get_brand_snapshot": {"brand": "sage"},
    "get_hook_examples": {"type": "question"},
}
PRIVATE = "PRIVATE_PROFILE_SENTINEL"
PUBLIC = dict(id="a1", title="A public example", url="https://feed.example/1")


class Lookup(unittest.TestCase):
    def test_all_methods_cap_rows_and_citations(self):
        for method, filters in METHODS.items():
            with self.subTest(method=method):
                result = lookup(method, dict(filters, limit=10000))
                self.assertEqual(result["status"], "synthetic")
                self.assertGreater(result["total"], CAP)
                self.assertEqual(len(result["items"]), 8)
                self.assertEqual(result["evidence"], [row["id"] for row in result["items"]])
                self.assertEqual(lookup(method, dict(filters, limit=1))["items"], result["items"][:1])
                self.assertNotIn(PRIVATE, json.dumps(result))
                result["items"][0]["hook"] = PRIVATE
                self.assertNotIn(PRIVATE, json.dumps(lookup(method, filters)))

    def test_no_profile_or_caller_approval_on_public_path(self):
        profile = dict(rows=[dict(PUBLIC, hook=PRIVATE)], settings={"feedback": [PRIVATE]})
        for method, filters in METHODS.items():
            for extra in (dict(rows=profile["rows"]), dict(profile=profile), dict(approved=True),
                          dict(provider="profile"), dict(source=PRIVATE), dict(limit=0), dict(limit=True)):
                with self.subTest(method=method, extra=list(extra)), self.assertRaises(ValueError):
                    lookup(method, {**filters, **extra})
        with self.assertRaises(ValueError):
            lookup("memory", {})
        with self.assertRaises(ValueError):
            lookup("get_brand_snapshot", {})

    def test_method_specific_filters_and_no_results(self):
        self.assertEqual(lookup("get_brand_snapshot", dict(brand=PRIVATE))["items"], [])
        self.assertEqual(lookup("get_hook_examples", dict(type="absent"))["items"], [])
        self.assertTrue(all(r["type"] == "question" for r in
                            lookup("get_hook_examples", dict(type="question"))["items"]))
        sample, = lookup("get_working_formats", dict(query="tutorial"))["items"]
        self.assertEqual((sample["format"], sample["brands"]), ("Tutorial", 3))
        top = lookup("get_whats_working", dict(platform="Reels"))["items"][0]
        # The second example leads with 175 / median(120, 110, 160).
        self.assertEqual((top["date"], top["baseline"], top["views"]), ("2026-01-05", 120, 175))
        self.assertEqual(lookup("get_brand_snapshot", dict(brand="Sage"))["items"][0]["kind"], "ad")

    def setUp(self):
        self.now = 0
        self.read = Mock(return_value=[PUBLIC])
        self.provider = PublicProvider("Fixture", "feed.example", self.read, clock=lambda: self.now)
        self.args = dict(query="travel", approved=True)

    def test_disabled_or_unapproved_never_calls_the_adapter(self):
        self.assertEqual(live_search(self.args)["status"], "disabled")
        for args in ({}, dict(query="travel"), dict(self.args, approved=False)):
            self.assertEqual(live_search(args, self.provider)["status"], "disabled")
        for args in (dict(self.args, approved=1), dict(self.args, url=PRIVATE), dict(self.args, query=" ")):
            with self.assertRaises(ValueError):
                live_search(args, self.provider)
        self.read.assert_not_called()

    def test_attribution_read_budget_and_time(self):
        def rows():
            for i in range(CAP):
                yield dict(PUBLIC, id=str(i))
            raise AssertionError("Read beyond page cap")
        self.read.return_value = rows()
        result = live_search(dict(self.args, limit=1000), self.provider)
        self.read.assert_called_once_with(query="travel", limit=8, timeout=5)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["provider"], "Fixture")
        self.assertEqual(result["retrieved_at"], "1970-01-01T00:00:00Z")
        self.assertEqual(result["evidence"], list(map(str, range(CAP))))
        self.assertEqual(set(result["items"][0]), {"id", "title", "url"})

    def test_outage_has_no_fallback_or_exception_text(self):
        self.read.side_effect = TimeoutError(PRIVATE)
        result = live_search(self.args, self.provider)
        self.assertEqual(result["status"], "outage")
        self.assertEqual(result["items"], [])
        self.assertNotIn(PRIVATE, json.dumps(result))
        self.read.assert_called_once()
        self.read.side_effect = None
        self.assertEqual(live_search(self.args, self.provider)["status"], "ok")

    def test_private_fields_and_invalid_links_reject_entire_page(self):
        for bad in (dict(PUBLIC, note=PRIVATE), dict(PUBLIC, url="https://other.example/1"),
                    dict(PUBLIC, url="https://feed.example/1?private=" + PRIVATE),
                    dict(PUBLIC, title={"private": PRIVATE}), PUBLIC):
            self.read.return_value = [PUBLIC, bad]
            result = live_search(self.args, self.provider)
            self.assertEqual(result["status"], "invalid_response")
            self.assertFalse(result["items"] or result["evidence"])
            self.assertNotIn(PRIVATE, json.dumps(result))

    def test_rolling_rate_windows_include_failed_calls(self):
        self.read.side_effect = TimeoutError()
        for batch in (15, 15, 10):
            for _ in range(batch):
                self.assertEqual(live_search(self.args, self.provider)["status"], "outage")
            self.assertEqual(live_search(self.args, self.provider)["status"], "rate_limited")
            self.now += 600
        self.assertEqual(self.read.call_count, 40)
        self.now = 86400
        self.assertEqual(live_search(self.args, self.provider)["status"], "outage")

    def test_historical_chart_metadata_never_exposes_or_refreshes_records(self):
        chart = connectors.Chart.__new__(connectors.Chart)
        meta = dict(state="stale", updated=0, source=connectors.DATASET,
                    csv_sha256=connectors.CSV_DIGEST, note=PRIVATE)
        chart.status = Mock(return_value=meta)
        chart.refresh = Mock()
        chart.read = Mock()
        result = chart_status(chart)
        self.assertTrue(result["historical"])
        self.assertEqual(result["status"], "stale")
        self.assertNotIn(PRIVATE, json.dumps(result))
        meta["csv_sha256"] = "unexpected"
        self.assertEqual(chart_status(chart)["status"], "unavailable")
        chart.refresh.assert_not_called()
        chart.read.assert_not_called()


if __name__ == "__main__":
    unittest.main()
