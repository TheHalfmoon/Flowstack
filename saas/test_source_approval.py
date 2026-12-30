"""Bounded alerts and social approval lifecycles. Only injected fixtures are read."""
from datetime import timedelta
import json
import os
from unittest.mock import patch

from django.core import mail
from django.test import TestCase, override_settings
from django.utils.timezone import now

from . import channels, jobs, social, tracking
from .models import Delivery, Receipt, Signal
from .services import start
from .test_channels import XML
from .test_core import identity
from .test_social import permission, responses


@override_settings(FLOW_PUBLIC_DATA=True)
class SourceApprovalTests(TestCase):
    def setUp(self):
        self.user = identity("publication")
        self.ws = start(self.user, "Publication", "example.invalid")
        self.ws.membership_set.update(alerts=True)
        self.host = "creativecommons.org"

    def test_replace_approval(self):
        terms = dict(permission("facebook"), workspace=str(self.ws.pk),
                     expires_at=(now() + timedelta(days=2)).isoformat())
        with patch.dict(os.environ, FLOW_SOCIAL_GRANTS=json.dumps([terms])):
            m = tracking.follow(self.user, self.ws.pk, "facebook", terms["target"], 24)
            with patch.object(social, "_https", side_effect=responses()["facebook"]):
                self.assertEqual(jobs.scan(m.pk), "ok")
            row, = tracking.active(self.ws)
            self.assertEqual(row.data["approval"], m.approval)
            self.assertNotIn(terms["approval_ref"], str(row.data))
            for update in (dict(approval_ref="new approval"), dict(retention_hours=1)):
                os.environ["FLOW_SOCIAL_GRANTS"] = json.dumps([dict(terms, **update)])
                self.assertEqual(tracking.active(self.ws), [])
                with self.assertRaises(social.ProviderError):
                    channels.collect(m)
            tracking.purge()
            self.assertFalse(Signal.objects.exists())
            m.refresh_from_db()
            self.assertTrue(m.paused)

    def article(self):
        m = tracking.follow(self.user, self.ws.pk, "news", self.host, 24)
        m.last_success = now() - timedelta(hours=2)
        m.save()
        row, = channels.published(self.host, lambda _: XML)
        row["published_at"] = (now() - timedelta(hours=1)).isoformat()
        with patch.object(channels, "collect", return_value=[row]):
            self.assertEqual(jobs.scan(m.pk), "ok")
        return m, row, Delivery.objects.get(kind="alert")

    def test_publication_is_not_an_attention_change(self):
        m, row, d = self.article()
        with self.captureOnCommitCallbacks(execute=True):
            jobs.deliver(d.pk)
        message, = mail.outbox
        self.assertEqual(message.subject, "New publication")
        self.assertIn(row["url"], message.body)
        self.assertIn(Signal.objects.get().ref, message.body)
        m.refresh_from_db()
        m.due = now() - timedelta(hours=1)
        m.save()
        with patch.object(channels, "collect", return_value=[dict(row, title="A revised title")]):
            self.assertEqual(jobs.scan(m.pk), "ok")
        self.assertEqual(Delivery.objects.filter(kind="alert").count(), 1)

    def test_withdraw_before_transmission(self):
        m, _, d = self.article()
        with self.captureOnCommitCallbacks(execute=True):
            jobs.deliver(d.pk)
            jobs.stop(self.user, self.ws.pk, m.pk)
        d.refresh_from_db()
        self.assertEqual(d.state, "suppressed")
        self.assertFalse(mail.outbox)
        self.assertFalse(Receipt.objects.filter(operation="digest").exists())
