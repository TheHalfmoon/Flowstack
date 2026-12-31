from datetime import timedelta
from unittest.mock import patch
from xml.etree import ElementTree as ET

from django.test import TestCase
from django.utils.timezone import now

from . import graphic, services
from .models import Observation, Receipt
from .test_core import identity, row


class EvidenceGraphicTests(TestCase):
    def setUp(self):
        self.owner = identity("graphics")
        self.ws = services.start(self.owner, "Graphic", "sample.invalid")
        self.path = f"/app/{self.ws.pk}/graphic/"
        self.client.force_login(self.owner)
        services.ingest(self.owner, self.ws.pk, [
            row("<script>hidden</script>"), row(day=2),
            dict(row(), id="second", kind="image", platform="owned"),
            dict(row(), id="excluded", kind="ad", platform="Meta")], 7)

    def submit(self, key="graphic.1"):
        return self.client.post(self.path, {"key": key, "rights": "yes"})

    def test_bilingual_download_retry_and_scoped_evidence(self):
        other = identity("elsewhere")
        other_ws = services.start(other, "Other", "other.invalid")
        services.ingest(other, other_ws.pk, [dict(row(), kind="text", id="foreign")], 7)
        self.assertEqual(self.client.get(self.path).status_code, 405)
        self.assertEqual(self.client.post(self.path, {"key": "test"}).status_code, 403)
        first = self.submit()
        self.assertEqual(first.status_code, 200)
        self.assertIn("attachment", first["Content-Disposition"])
        root = ET.fromstring(first.content)
        desc = root.find("{http://www.w3.org/2000/svg}desc").text
        self.assertIn("Video / فيديو 1", desc)
        self.assertIn("Image / صورة 1", desc)
        self.assertIn("Text / نص 0", desc)
        self.assertIn("Ad / إعلان 0", desc)
        self.assertNotIn(b"hidden", first.content)
        self.assertIn(b"2025-02-02", first.content)
        self.assertEqual(first.content, self.submit().content)
        receipt = Receipt.objects.get(workspace=self.ws)
        self.assertTrue(receipt.settled)
        self.assertEqual(receipt.meters, ["images"])
        self.assertEqual(services.usage(self.ws, now())["images"], 1)
        self.client.force_login(other)
        self.assertEqual(self.submit().status_code, 403)

    def test_failure_release_and_expiry_during_render(self):
        with patch("saas.graphic.render_svg", side_effect=RuntimeError("renderer offline")):
            with self.assertRaises(RuntimeError):
                graphic.generate(self.owner, self.ws.pk, "graphic.1")
        self.assertFalse(Receipt.objects.exists())

        def expire(rows):
            Observation.objects.filter(workspace=self.ws).update(expires=now())
            return b"stale"
        with patch("saas.graphic.render_svg", side_effect=expire):
            self.assertEqual(self.submit().status_code, 422)
        self.assertFalse(Receipt.objects.exists())

    def test_replay_checks_entitlement_and_current_evidence(self):
        self.assertEqual(self.submit().status_code, 200)
        services.ingest(self.owner, self.ws.pk, [dict(row(), id="new")], 7)
        self.assertEqual(self.submit().status_code, 409)
        self.ws.state = "expired"
        self.ws.save(update_fields=["state"])
        self.assertEqual(self.submit().status_code, 429)
        self.assertEqual(Receipt.objects.count(), 1)

    def test_budget_boundary_and_utc_rollover(self):
        caps = services.limits(self.ws)
        with patch("saas.services.limits", return_value={**caps, "images": 1}):
            self.assertEqual(self.submit().status_code, 200)
            self.assertEqual(self.submit("graphic.2").status_code, 429)
            self.assertEqual(self.submit().status_code, 200)
            start = now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            Receipt.objects.update(reserved=start-timedelta(seconds=1))
            self.assertEqual(self.submit("graphic.2").status_code, 200)
            self.assertEqual(services.usage(self.ws, now())["images"], 1)
