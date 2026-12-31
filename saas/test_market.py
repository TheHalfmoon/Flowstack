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
            self.assertContains(result, "الافتتاحيات" if lang=="ar" else "Opening performance")
            ranks = result.context["openings"]
            self.assertEqual({group["account"] for group in ranks},{"north","south"})
            for group in ranks:
                self.assertEqual(group["days"], 12)
                self.assertEqual(group["ratio"], 1.0)
                self.assertLessEqual(group["low"]["lift"], group["ratio"])
                self.assertGreaterEqual(group["high"]["lift"], group["ratio"])
            feedback = self.client.get(self.path, {"tab":"questions", "lang":lang})
            self.assertEqual([p["count"] for p in feedback.context["repeats"]], [6,6])
            self.assertContains(feedback, "الآراء المتكررة" if lang=="ar" else "Repeated feedback")
        self.assertFalse(self.client.get(self.path, {"tab":"hooks","q":"Two mugs"}).context["openings"])

    def test_creator_requires_attribution(self):
        rows = dataset()["observations"][:3]
        rows.append(dict(dataset()["observations"][3], attribution="partner"))
        for row, status in zip(rows,("official","partner","uncertain")):
            row.update(attribution=status, attribution_source=row["source"])
        ingest(self.u, self.w.pk, rows, 7)
        for lang in ("ar", "en"):
            result = self.client.get(self.path, {"tab":"creators","lang":lang})
            self.assertEqual({x["creator_type"] for x in result.context["page"]},{"official","partner"})
            self.assertEqual(result.context["page"].paginator.count, 2)

    def test_matching_cohorts_and_repeated_voices(self):
        from .market import summarize
        entries = [dict(ref=str(n), provider="feed", account="same", kind="video", brand="A",
                    brand_id="a", format="intro", format_id="f", version="v1", age=1,
                    published_at=f"2026-11-0{n+1}", family="question", samples=4, title="Why?",
                    lift=lift, signals=[dict(text="How?",label="question")]*2)
                   for n,lift in enumerate((1.0,1.5,5.0))]
        summary = summarize(entries)
        self.assertEqual(summary["openings"][0]["ratio"],1.5)
        self.assertEqual(summary["repeats"][0]["count"],3)
        self.assertEqual(summarize(entries[:1])["repeats"],[])
        for field in ("account","brand","brand_id","provider","media_type","kind","format",
                      "format_id","version","age","family"):
            self.assertFalse(summarize([*entries[:2],dict(entries[2], **{field:"other"})])["openings"],field)

    def test_above_baseline_suggestion(self):
        rows = dataset()["observations"][:8]
        for n,item in enumerate(rows):
            item.update(views=100*(n+1))
        ingest(self.u, self.w.pk, rows, 7)
        for lang, message in (("ar","اختبار مقترح"),("en","Next test for")):
            result = self.client.get(self.path, {"tab":"hooks","lang":lang})
            self.assertContains(result,message)
            self.assertGreater(result.context["openings"][0]["ratio"],1)
