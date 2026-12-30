"""In-memory CI artifact checks. No compilers or native libraries required."""
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from native.metrics import METHODS, verify_reports


class NativeReport(unittest.TestCase):
    def setUp(self):
        stats = dict(exact=True, kernel=dict(iterations=9))
        self.kernel = dict(methods={k: stats for k in METHODS})
        self.daily = dict(sha=os.environ.get("GITHUB_SHA"),
                          source_head_sha=os.environ.get("FLOWSTACK_HEAD_SHA"),
                          trials=5, differential=dict(exact=True), sizes={})
        for n in (1000, 10000, 100000, 1000000):
            trials = {k: [dict(records=n, output_sha256="sample") for _ in range(5)] for k in METHODS}
            self.daily["sizes"][str(n)] = dict(trials=trials, output_sha256="sample")

    def verify(self, scale=False):
        def load(path):
            if path.name == "kernel.json" and not scale:
                return json.dumps(self.kernel).encode()
            self.assertEqual(path.name, "daily1m.json" if scale else "daily.json")
            return json.dumps(self.daily).encode()
        with patch.object(Path, "read_bytes", load):
            verify_reports("reports", scale=scale)

    def test_missing_frame_backend(self):
        self.verify()
        del self.kernel["methods"]["rust"]
        with self.assertRaises(KeyError):
            self.verify()

    def test_missing_trial_and_wrong_revision(self):
        self.daily["sizes"]["100000"]["trials"]["c"].pop()
        with self.assertRaises(ValueError):
            self.verify()
        self.daily["sha"] = "unexpected revision"
        with self.assertRaises(ValueError):
            self.verify(scale=True)

    def test_scale_checks_each_digest(self):
        self.verify(scale=True)
        self.daily["sizes"]["1000000"]["trials"]["cpp"][2]["output_sha256"] = "other"
        with self.assertRaises(ValueError):
            self.verify(scale=True)
