from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.utils.timezone import now
from allauth.account.models import EmailAddress

from .models import Membership, Observation, Receipt, Workspace
from .services import (start, invite, accept, change, execute, member, ingest,
                       allowed_tools, Limit, reserve, settle, usage, limits)


def identity(name):
    u = User.objects.create_user(name, name+"@"+"example.invalid")
    EmailAddress.objects.create(user=u, email=u.email, verified=True, primary=True)
    return u


def row(hook="One", day=1, views=12):
    stamp = f"2025-02-{day:02}T00:00:00Z"
    return dict(platform="source", account="brand", id="post", brand="Example", kind="video",
        hook=hook, topic="topic", format="comparison", published_at="2025-02-01T00:00:00Z",
        observed_at=stamp, views=views, source="https://example.invalid/item",
        url="https://example.invalid/item")


class TenantTests(TestCase):
    def setUp(self):
        self.a, self.b = identity("amber"), identity("blue")
        self.first = start(self.a, "One", "a.invalid")
        self.second = start(self.b, "Two", "b.invalid")

    def test_identity_and_trial(self):
        self.assertEqual(start(self.a, "Another", "c.invalid").state, "expired")
        with self.assertRaises(PermissionDenied):
            member(self.b, self.first.pk)
        EmailAddress.objects.filter(user=self.a).update(verified=False)
        with self.assertRaises(PermissionDenied):
            member(self.a, self.first.pk)

    def test_invitation_transfer_removal(self):
        w = self.first
        self.assertEqual(limits(w)["seats"], 2)
        w.state = "active"
        w.save()
        with self.assertRaises(Limit):
            invite(self.a, w.pk, self.b.email, "analyst")
        w.plan = "pro"
        w.save()
        token = invite(self.a, w.pk, self.b.email, "analyst").pk
        with self.assertRaises(PermissionDenied):
            accept(self.a, token)
        accept(self.b, token)
        with self.assertRaises(PermissionDenied):
            accept(self.b, token)
        with self.assertRaises(PermissionDenied):
            member(self.b, w.pk, "billing")
        who = Membership.objects.get(workspace=w, user=self.b)
        change(self.a, w.pk, who.pk, "owner")
        member(self.b, w.pk, "billing")
        old = Membership.objects.get(workspace=w, user=self.a)
        change(self.b, w.pk, old.pk, "remove")
        with self.assertRaises(PermissionDenied):
            member(self.a, w.pk)

    def test_historical_isolation(self):
        for u, w, text in [(self.a, self.first, "Red"), (self.b, self.second, "Blue")]:
            self.assertEqual(ingest(u, w.pk, [row(text), row(text+"2", 2)], 7), 2)
            self.assertEqual(ingest(u, w.pk, [row(text)], 7), 0)
        ref = Observation.objects.filter(workspace=self.first).order_by("observed").first().ref
        self.assertEqual(Observation.objects.filter(ref=ref).count(), 2)
        result = execute(self.a, self.first.pk, "get_evidence", {"id": ref}, "one", "api")
        self.assertIn("Red", str(result))
        self.assertNotIn("Blue", str(result))
        with self.assertRaises(ValueError):
            ingest(self.a, self.first.pk, [row("replacement")], 7)
        Observation.objects.filter(workspace=self.first).update(expires=now())
        self.assertEqual(execute(self.a, self.first.pk, "research", {}, "two", "web")["items"], [])

    def test_scope_recheck_and_deduplication(self):
        w = self.first
        names = {x["name"] for x in allowed_tools(self.a, w.pk)}
        self.assertTrue({"search_intelligence", "research"} <= names)
        self.assertFalse({"manage_memory", "watch_limit", "public_lookup", "analyze_video"} & names)
        with self.assertRaises(PermissionDenied):
            execute(self.a, w.pk, "watch_limit", {"limit": 400}, "x", "web")
        decisions = iter([True, False])
        with self.assertRaises(PermissionDenied):
            execute(self.a, w.pk, "research", {}, "x", grant=lambda: next(decisions))
        self.assertEqual(Receipt.objects.count(), 0)
        execute(self.a, w.pk, "research", {}, "x", "api")
        self.assertTrue(execute(self.a, w.pk, "research", {}, "x", "api")["replayed"])
        with self.assertRaises(ValueError):
            execute(self.a, w.pk, "briefing", {}, "x", "api")
        self.assertEqual(usage(w, now())["research"], 1)

    def test_failed_operations_released_and_expiry(self):
        w = self.first
        with patch("engine.operate", side_effect=ValueError):
            with self.assertRaises(ValueError):
                execute(self.a, w.pk, "research", {}, "retry", "api")
        self.assertFalse(Receipt.objects.exists())
        w.until = now()
        w.save()
        with self.assertRaises(Limit):
            member(self.a, w.pk)
        for action in ("export", "billing", "erase"):
            member(self.a, w.pk, action)

    def test_meter_last_unit(self):
        with patch("saas.services.limits", return_value={**limits(self.first), "research": 1}):
            w, _, r = reserve(self.a, self.first.pk, "research", "research", {}, "one", "web", ["research"])
            with self.assertRaises(Limit):
                reserve(self.a, w.pk, "research", "research", {}, "two", "web", ["research"])
            settle(r, "research", lambda ws: None)
            with self.assertRaises(PermissionDenied):
                settle(r, "research", lambda ws: None)
