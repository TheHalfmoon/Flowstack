from unittest.mock import patch
from datetime import timedelta
from django.test import TestCase, override_settings
from django.utils.timezone import now
from . import jobs, tracking, channels
from .models import Monitor, Signal
from .services import start, ingest
from .test_core import identity
from .test_catalog import dataset
from .test_channels import XML
from .showcase import edition
import postral


class MarketTests(TestCase):
    def setUp(self):
        self.u = identity("analyst")
        self.w = start(self.u, "Tea", "tea.invalid")
        self.path = f"/app/{self.w.pk}/market/"
        self.client.force_login(self.u)

    def test_imported_comparisons(self):
        ingest(self.u, self.w.pk, dataset()["observations"], 7)
        for lang in ("en","ar"):
            for tab, count in {"ads":4, "videos":30, "outliers":2, "questions":6}.items():
                r = self.client.get(self.path, {"tab":tab, "lang":lang})
                self.assertContains(r, "Market explorer" if lang=="en" else "مستكشف السوق")
                self.assertEqual(r.context["page"].paginator.count, count)
                if tab=="ads":
                    self.assertEqual(r.context["page"][0]["span"], 5)
                if tab=="outliers":
                    self.assertGreaterEqual(r.context["page"][0]["lift"], 3)
            self.assertEqual(self.client.get(self.path, {"q":"Travel mug"}).context["page"].paginator.count, 34)
            self.assertEqual(self.client.get(self.path, {"q":"كوب"}).context["page"].paginator.count, 30)
        self.client.force_login(identity("outsider"))
        self.assertEqual(self.client.get(self.path).status_code, 403)

    @override_settings(FLOW_PUBLIC_DATA=True)
    def test_channel_form_and_label(self):
        body = dict(provider="news", feed="creativecommons.org", interval=24)
        self.assertEqual(self.client.post(self.path, body).status_code, 403)
        self.assertEqual(self.client.post(self.path, dict(body,consent="yes")).status_code, 302)
        with patch.object(channels, "collect", return_value=channels.published(body["feed"], lambda _: XML)):
            jobs.tick()
        self.assertEqual(Signal.objects.count(), 1)
        self.assertContains(self.client.get(self.path), "New campaign")
        self.assertContains(self.client.get(self.path+"?lang=ar"), "لا يتوفر رقم للتفاعل")
        Signal.objects.update(expires=now()-timedelta(seconds=1))
        self.assertNotContains(self.client.get(self.path), "New campaign")
        tracking.purge()
        self.assertFalse(Signal.objects.exists())

    def test_public_report_and_pending_exports(self):
        self.client.logout()
        for lang in ("en","ar"):
            for section in edition()["sections"]:
                response = self.client.get("/demo/medscale/"+section["id"]+"/?lang="+lang)
                self.assertEqual(response.context["current"]["title"],section["title"][lang])
            for day in range(1,8):
                data = self.client.get(f"/demo/medscale/draft/{lang}/{day}/")
                self.assertIn("attachment", data.headers["Content-Disposition"])
                postral.verify(data.json())
                self.assertEqual(data.json()["approval"],"pending")
        self.assertEqual(self.client.get("/demo/medscale/draft/ar/8/").status_code,404)
        self.assertEqual(self.client.get("/demo/medscale/unknown/").status_code,404)

    def test_opening_and_feedback_evidence(self):
        ingest(self.u, self.w.pk, dataset()["observations"], 7)
        for lang in ("ar","en"):
            result = self.client.get(self.path, {"tab":"hooks", "lang":lang})
            self.assertContains(result, "الافتتاحيات" if lang=="ar" else "Which openings")
            ranks = result.context["openings"]
            self.assertEqual({group["account"] for group in ranks},{"north","south"})
            for group in ranks:
                self.assertGreaterEqual(group["days"], 3)
                self.assertLessEqual(group["low"]["lift"], group["ratio"])
                self.assertGreaterEqual(group["high"]["lift"], group["ratio"])
            feedback = self.client.get(self.path, {"tab":"questions", "lang":lang})
            self.assertEqual([p["count"] for p in feedback.context["repeats"]], [6,6])
            self.assertContains(feedback, "الآراء المتكررة" if lang=="ar" else "Repeated feedback")
        self.assertFalse(self.client.get(self.path, {"tab":"hooks","q":"Two mugs"}).context["openings"])

    def test_creator_requires_attribution(self):
        rows = dataset()["observations"][:3]
        for row, status in zip(rows,("official","partner","uncertain")):
            row.update(attribution=status, attribution_source=row["source"])
        ingest(self.u, self.w.pk, rows, 7)
        for lang in ("ar", "en"):
            result = self.client.get(self.path, {"tab":"creators","lang":lang})
            self.assertEqual({x["creator_type"] for x in result.context["page"]},{"official","partner"})
