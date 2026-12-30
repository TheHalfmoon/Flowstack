from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils.timezone import now

import ledger
import postral
from .comparison import compare, propose
from .models import Membership, Monitor, Observation, Organization, Scan, Snapshot, Workspace


class ComparisonTests(TestCase):
    def setUp(self):
        self.at = now().replace(microsecond=0)
        self.user = User.objects.create(username="fixture")
        org = Organization.objects.create(name="Fixture")
        self.ws, self.other = [
            Workspace.objects.create(
                owner=self.user, organization=org, name=name, domain="example.org",
                until=self.at + timedelta(days=2),
            ) for name in ("One", "Two")
        ]
        self.owner = Membership.objects.create(workspace=self.ws, user=self.user, role="owner")

    def add(self, hours, **changes):
        stamp = self.at - timedelta(hours=hours)
        event = ledger.normalize({
            "platform": "Fixture", "account": "Studio", "brand": "Example", "id": "a",
            "kind": "ad", "campaign": "Alpha", "text": "Find a route today", "hook": "Find a route",
            "topic": "routes", "format": "text", "published_at": None,
            "observed_at": stamp.isoformat(), "views": None, "active": True, "impressions": 100,
            "source": "https://source.example/a", "url": "https://post.example/a", **changes,
        })
        return Observation.objects.create(
            workspace=self.ws, ref=ledger.reference(event), item=ledger.item_key(event),
            facts=ledger.digest(event), observed=stamp, seq=1, event=event,
            expires=self.at + timedelta(days=1),
        )

    def test_ad_change_and_pending_proposal(self):
        left = self.add(4)
        right = self.add(1, campaign="Beta", hook="Choose a route", text="Choose a route today",
                         impressions=150, active=False, attribution="partner",
                         attribution_source="https://partner.example/credit")
        card, = compare(self.ws)
        self.assertTrue(card["new_campaign"])
        self.assertEqual(card["trend"], {"impressions": 50})
        self.assertIn("inactive", card["after"])
        self.assertIn("partner", card["creator"])
        self.assertEqual(card["evidence"], [left.ref, right.ref])
        self.assertEqual(card["span"]["end"], len("Choose a route"))
        self.assertIn("قارن", compare(self.ws, "ar")[0]["idea"])
        when = (self.at + timedelta(hours=1)).isoformat()
        with patch("postral.transfer", side_effect=AssertionError):
            result = propose(self.ws, right.ref, "Fixture", "threads", when)
        postral.verify(result["proposal"])
        self.assertEqual(result["schedule"]["approval"], "pending")
        self.assertIsNone(result["feedback"]["result"])
        self.assertEqual(compare(self.other), [])
        with self.assertRaises(ValueError):
            propose(self.other, right.ref, "Fixture", "x", when)
        Observation.objects.filter(pk=left.pk).update(expires=self.at)
        self.assertEqual(compare(self.ws)[0]["status"], "gap")
        with self.assertRaises(ValueError):
            propose(self.ws, right.ref, "Fixture", "x", when)

    def test_label_alone_and_recurring_campaign(self):
        self.add(5)
        self.add(3, campaign="Beta")
        card, = compare(self.ws)
        self.assertEqual(card["status"], "unchanged")
        self.assertFalse(card["new_campaign"])
        self.add(1, hook="Try a new direction", text="Try a new direction")
        self.assertFalse(compare(self.ws)[0]["new_campaign"])

    def test_first_seen_distinct_ad_does_not_compare_different_counters(self):
        first = self.add(5)
        second = self.add(2, id="b", campaign="Beta", hook="Compare fares", text="Compare fares")
        card = compare(self.ws)[0]
        self.assertTrue(card["new_campaign"])
        self.assertEqual(card["evidence"], [first.ref, second.ref])
        self.assertEqual(card["trend"], {})

    def test_unconfirmed_video_and_visibility(self):
        published = (self.at - timedelta(days=5)).isoformat()
        self.add(40, kind="video", published_at=published, views=20)
        second = self.add(30, kind="video", published_at=published, views=17, attribution="partner")
        card, = compare(self.ws)
        self.assertEqual(card["status"], "stale")
        self.assertEqual(card["trend"]["views"], -3)
        self.assertFalse(card["can_propose"])
        self.assertFalse(card["creator"])
        Observation.objects.filter(pk=second.pk).update(seq=2)
        self.assertEqual(compare(self.ws)[0]["status"], "gap")

    def test_article_coverage_and_failed_scan(self):
        m = Monitor.objects.create(workspace=self.ws, approver=self.owner,
                                   provider="wikimedia", target="en:Example")
        for days, value in [(2, 5), (1, 8)]:
            Snapshot.objects.create(
                workspace=self.ws, monitor=m, ref=str(days), value=value,
                url="https://en.wikipedia.org/wiki/Example", day=self.at.date() - timedelta(days=days),
                expires=self.at + timedelta(hours=1),
            )
        Scan.objects.create(workspace=self.ws, monitor=m, outcome="ok")
        card, = compare(self.ws)
        self.assertEqual(card["trend"], {"pageviews": 3})
        self.assertEqual(card["evidence"], ["2", "1"])
        self.assertFalse(card["new_campaign"])
        self.assertFalse(card["can_propose"])
        self.assertEqual(compare(self.other), [])
        Scan.objects.create(workspace=self.ws, monitor=m, outcome="failed")
        self.assertEqual(compare(self.ws)[0]["status"], "failed")
        Scan.objects.create(workspace=self.ws, monitor=m, outcome="empty")
        self.assertEqual(compare(self.ws)[0]["status"], "gap")
        Scan.objects.create(workspace=self.ws, monitor=m, outcome="ok")
        Snapshot.objects.filter(monitor=m, ref="1").update(expires=self.at)
        self.assertEqual(compare(self.ws)[0]["status"], "gap")
