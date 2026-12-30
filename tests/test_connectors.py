import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request
import connectors as c

HEADER = b"video_id,publish_time,channel_title,trending_date,views\n"
SAMPLE = b"AAAAAAAAAAA,2020-01-01T15:29:04.000Z,Example,20.02.01,2500\n"
CSV = HEADER + SAMPLE

class PublicChartTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.now = 1000
        self.calls = 0
        self.response = CSV
        self.source = c.Chart(self.folder, transport=self.get, clock=lambda: self.now)
        pin = patch.object(c, "CSV_DIGEST", hashlib.sha256(CSV).hexdigest())
        pin.start()
        self.addCleanup(pin.stop)

    def get(self):
        self.calls += 1
        if isinstance(self.response, Exception):
            raise self.response
        return self.response

    def test_approval_ttl_outage_recovery(self):
        self.assertEqual(self.source.status()["state"], "empty")
        with self.assertRaises(ValueError):
            self.source.refresh()
        self.assertEqual(self.calls, 0)
        self.assertEqual(self.source.refresh(approve=True)["state"], "fresh")
        saved = self.source.read()
        self.assertEqual(c.daily_rows(saved)[0]["views"], 2500)
        with self.assertRaises(ValueError):
            self.source.refresh(approve=True)
        self.now += c.CACHE_TTL
        with self.assertRaises(ValueError):
            self.source.read()
        self.response = TimeoutError("failure")
        self.assertEqual(self.source.refresh(approve=True)["failure"], "outage")
        self.assertEqual(self.source.read(allow_stale=True), saved)
        self.response = CSV
        self.now += 60
        self.assertEqual(self.source.refresh(approve=True)["state"], "fresh")
        self.assertEqual(self.calls, 3)

    def test_throttle(self):
        self.response = HTTPError(c.ENDPOINT, 429, "slow", {"Retry-After": "7200"}, None)
        meta = self.source.refresh(approve=True)
        self.assertEqual(meta["failure"], "rate_limit")
        self.now += 7199
        with self.assertRaises(ValueError):
            self.source.refresh(approve=True)
        self.assertEqual(self.calls, 1)

    def test_delete_survives_stale_file_and_preserves_neighbors(self):
        self.source.refresh(approve=True)
        prior = self.source.file.read_bytes()
        neighbor = self.folder / "other.json"
        neighbor.write_bytes(b"keep")
        with self.assertRaises(ValueError):
            self.source.delete()
        self.source.delete(approve=True)
        self.assertFalse(self.source.file.exists())
        self.assertEqual(neighbor.read_bytes(), b"keep")
        self.source.file.write_bytes(prior)
        with self.assertRaises(ValueError):
            self.source.read(allow_stale=True)

    def test_explicit_legacy_export(self):
        import json
        target = self.folder / "export.json"
        self.source.refresh(approve=True)
        with self.assertRaises(ValueError):
            c.export_profile(self.source, target)
        self.assertFalse(target.exists())
        self.assertEqual(c.export_profile(self.source, target, approve=True)["rows"], 1)
        row = json.loads(target.read_bytes())["rows"][0]
        self.assertEqual((row["id"],row["date"],row["source"]), ("AAAAAAAAAAA","2020-01-01",c.DATASET))
        self.assertNotIn("observed_at",row)
        with self.assertRaises(FileExistsError):
            c.export_profile(self.source, target, approve=True)
        self.now += c.CACHE_TTL
        with self.assertRaises(ValueError):
            c.export_profile(self.source, self.folder / "stale.json", approve=True)

    def test_response_change_and_cache_damage(self):
        self.source.refresh(approve=True)
        self.now += 90
        self.response = CSV + SAMPLE
        self.assertEqual(self.source.refresh(approve=True)["state"], "stale")
        self.source.file.write_bytes(b"{}")
        with self.assertRaises(ValueError):
            self.source.read(allow_stale=True)

    def test_conflicts_and_coverage(self):
        other = SAMPLE.replace(b"AAAAAAAAAAA", b"BBBBBBBBBBB")
        values = CSV + SAMPLE + other + other.replace(b"2500", b"10") + other.replace(b"2500", b"-1")
        data = c.parse_chart(values)
        self.assertEqual(data["stats"], dict(input_rows=5, duplicate=1, conflicting=2, invalid=1))
        self.assertEqual(len(data["rows"]), 1)
        with self.assertRaises(ValueError):
            c.parse_chart(b"wrong\nbad\n")

    def test_origin(self):
        with self.assertRaises(ValueError):
            c.DatasetRedirect().redirect_request(Request(c.ENDPOINT), None, 302, "", {}, "https://example.org/")

if __name__ == "__main__":
    unittest.main()
