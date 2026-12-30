"""Synthetic, offline acceptance checks for P040 and P041."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ad_research import analyze
import ledger


def event(platform="Meta", day=1, **fields):
    row = dict(platform=platform, id="7", account="a", brand="Lake", kind="ad",
               published_at=None, observed_at=f"2026-03-{day:02d}T08:00:00Z",
               source=f"https://local.example/snapshot/{day}", url="https://local.example/7",
               hook="A reusable cup", topic="Coffee", format="Image", views=None)
    row.update(fields)
    return row


def archive(*events):
    # Give the analyzer the complete projected history, as the operation does.
    records = {}
    ledger.project(events, records)
    return list(records.values())


class AdResearch(unittest.TestCase):
    def test_mixed_providers_and_unknown_google_fields(self):
        rows = archive(event("Google Ads", active=True), event(active=False),
                       event("TikTok", active=True),
                       event("Google", kind="video", published_at="2026-03-01T03:00:00Z", views=15))
        google = analyze(rows, {"provider": "google"})
        meta = analyze(rows, {"provider": "meta"})
        g, = google["items"]
        m, = meta["items"]
        self.assertEqual((g["raw_id"], m["raw_id"]), ("7", "7"))
        self.assertNotEqual(g["id"], m["id"])
        self.assertEqual(g["status"], "unknown")
        for key in ("status_id", "google_status", "meta_active", "impressions", "clicks",
                    "views", "campaign", "spend", "profitability"):
            self.assertIsNone(g[key])
        self.assertEqual((m["status"], m["meta_active"]), ("inactive", False))
        self.assertIsNone(m["google_status"])
        self.assertEqual(google["evidence"], [g["id"]])
        self.assertEqual(meta["evidence"], [m["id"]])

    def test_failed_scan_does_not_end_delivery_or_add_a_sighting(self):
        first = ledger.normalize(event("Meta Ads", 2, active=True))
        rows = archive(first)
        args = dict(provider="meta", account="a", failed_scans=["2026-03-06", "2026-03-01"])
        original = deepcopy((args, rows))
        result = analyze(rows, args)
        item, = result["items"]
        self.assertEqual(result["as_of"], "2026-03-06")
        self.assertEqual(item["missing_scans"], ["2026-03-06"])
        self.assertEqual(item["last_seen"], "2026-03-02")
        self.assertEqual((item["days"], item["sightings"], item["status"]), (1, 1, "active"))
        self.assertEqual(result["evidence"], [ledger.reference(first)])
        self.assertEqual(original, (args, rows))
        self.assertEqual(analyze(rows, dict(provider="meta"))["items"][0]["missing_scans"], [])

    def test_transitions_require_explicit_status_and_respect_cutoff(self):
        events = [event(day=1, active=True), event(day=3, active=True), event(day=5),
                  event(day=6, active=False), event(day=8, active=True)]
        rows = archive(*reversed(events))
        args = dict(provider="meta", account="a", failed_scans=["2026-03-04", "2026-03-07"])
        early, = analyze(reversed(rows), dict(args, as_of="2026-03-05"))["items"]
        self.assertEqual(early["status_id"], ledger.reference(events[1]))
        self.assertEqual(early["status_source"], events[1]["source"])
        self.assertEqual(early["id"], ledger.reference(events[2]))
        self.assertEqual(early["missing_scans"], ["2026-03-04"])
        self.assertEqual(early["evidence"], list(map(ledger.reference, events[:3])))
        middle, = analyze(rows, dict(args, as_of="2026-03-07"))["items"]
        self.assertEqual(middle["status"], "inactive")
        final, = analyze(rows, args)["items"]
        self.assertEqual([s["status"] for s in final["status_changes"]], ["active", "inactive", "active"])
        self.assertEqual([s["id"] for s in final["status_changes"]],
                         [ledger.reference(events[i]) for i in (0, 3, 4)])

    def test_google_changes_and_latest_snapshot_without_stale_counts(self):
        first = event("Google", google_status="ENABLED", clicks=5, impressions=18)
        second = event("Google", 2, google_status="PAUSED", campaign="Trial", clicks=0)
        third = event("Google", 3, google_status="REMOVED")
        rows = archive(first, second, third)
        result = analyze(rows, dict(provider="google", as_of="2026-03-02"))
        item, = result["items"]
        self.assertEqual((item["google_status"], item["campaign"], item["clicks"]), ("PAUSED", "Trial", 0))
        self.assertIsNone(item["meta_active"])
        self.assertIsNone(item["impressions"])
        self.assertEqual(item["status_observed_at"], second["observed_at"])
        self.assertEqual(analyze(rows, dict(provider="google"))["items"][0]["status"], "removed")

    def test_one_day_two_observations_and_known_publication(self):
        old = "2025-09-01T17:00:00Z"
        a = event("Facebook Ads", published_at=old, hook="First")
        b = event("Facebook Ads", published_at=old, observed_at="2026-03-01T22:00:00Z", hook="Second")
        rows = archive(a, b)
        item, = analyze(rows, dict(provider="meta", q="first"))["items"]
        self.assertEqual((item["days"], item["sightings"], item["observed_dates"]), (1, 2, 1))
        self.assertEqual(item["creative_variants"], 2)
        self.assertEqual((item["matched_id"], item["id"]), (ledger.reference(a), ledger.reference(b)))
        self.assertEqual(item["published_at"], old)

    def test_provider_scope_account_isolation_and_arabic(self):
        rows = archive(event("Instagram", account="a", hook="فِنْجَان", active=True),
                       event("Instagram", account="A", hook="فنجان", active=False),
                       event("Instagram Ads", account="a", hook="فنجان", brand="Other"))
        args = dict(provider="meta", account="a", brand="Lake", q="فنـجان", language="ar")
        ar, = analyze(rows, args)["items"]
        en, = analyze(rows, dict(args, language="en"))["items"]
        self.assertEqual(ar["id"], en["id"])
        self.assertEqual(ar["status"], "active")
        self.assertIn("نشط", ar["summary"])
        self.assertIn("الربحية", ar["notice"])
        self.assertIn("Reported active", en["summary"])
        self.assertEqual(analyze(rows, dict(args, q="absent"))["items"], [])

    def test_rank_and_evidence_are_stable_across_pages(self):
        rows = archive(event(id="long"), event(day=11, id="long"),
                       event(id="unknown"), event(id="zero", views=0),
                       event(id="tie1", views=42), event(id="tie2", views=42))
        combined = analyze(rows, dict(provider="meta"))
        self.assertEqual([r["raw_id"] for r in combined["items"]],
                         ["long"] + [r["raw_id"] for r in sorted(rows, key=lambda r: r["id"])
                                     if r["raw_id"].startswith("tie")] + ["zero", "unknown"])
        for i, expected in enumerate(combined["items"]):
            page = analyze(reversed(rows), dict(provider="meta", offset=i, limit=1))
            self.assertEqual(page["items"], [expected])
            self.assertEqual(page["evidence"], expected["evidence"])
        self.assertEqual(len(set(combined["evidence"])), 6)

    def test_legacy_spans_cannot_supply_sighting_counts(self):
        row = dict(id="A", brand="Lake", account="a", platform="Google Ads", kind="ad",
                   hook="Old", format="Text", source="https://local.example/a",
                   date="2026-01-01", last_seen="2026-01-04", views=20)
        result = analyze([row], dict(provider="google", as_of="2026-01-03"))
        self.assertEqual(result["items"], [])
        item, = analyze([row], dict(provider="google"))["items"]
        self.assertEqual((item["days"], item["span_basis"], item["sightings"]), (4, "legacy_dates", None))
        with self.assertRaises(ValueError):
            analyze([dict(row, last_seen="2025-12-31")], dict(provider="google"))

    def test_invalid_requests_and_statuses(self):
        for changes in (dict(provider="other"), dict(language="fr"), dict(limit=True), dict(offset=-1),
                        dict(as_of="2026-02-29"), dict(failed_scans=["2026-03-09"]),
                        dict(account="a", failed_scans=["2026-03-09"] * 2),
                        dict(account="a", failed_scans=["bad"]), dict(q="  "), dict(extra=True)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                analyze([], {**dict(provider="google"), **changes})
        with self.assertRaises(ValueError):
            analyze(archive(event("Google Ads", google_status="ACTIVE")), dict(provider="google"))
        with self.assertRaises(ValueError):
            analyze(archive(event(active="false")), dict(provider="meta"))
        with self.assertRaises(ValueError):
            analyze([event()], dict(provider="meta"))


if __name__ == "__main__":
    unittest.main()
