from dataclasses import replace
from datetime import timedelta
from unittest.mock import Mock
from uuid import uuid4

from django.test import TestCase, override_settings
from django.utils.timezone import now

from .jobs import deliver, enqueue, follow
from .models import Audit, Delivery, Membership, Monitor, Organization, Receipt, Scan, Snapshot, Workspace
from .slack import Consent, dispatch
from .test_core import identity


@override_settings(FLOW_PUBLIC_DATA=True, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class SandboxSlackTests(TestCase):
    def setUp(self):
        self.user = identity("sandbox")
        self.workspace = Workspace.objects.create(
            organization=Organization.objects.create(name="Fixture"), owner=self.user,
            name="Private fixture", domain="example.invalid", until=now()+timedelta(days=2),
        )
        self.person = Membership.objects.create(workspace=self.workspace, user=self.user, role="owner")
        self.person.digest = "daily"
        self.person.language = "ar"
        self.person.save()
        self.monitor = follow(self.user, self.workspace.pk, "en:Example")
        t = now()
        for day, count in ((2, 5), (1, 12)):
            Snapshot.objects.create(
                workspace=self.workspace, monitor=self.monitor, day=t.date()-timedelta(days=day),
                expires=t+timedelta(days=1), value=count, url="https://en.wikipedia.org/wiki/Example",
                ref=str(day).zfill(64),
            )
        Scan.objects.create(workspace=self.workspace, monitor=self.monitor, outcome="ok")
        Monitor.objects.filter(pk=self.monitor.pk).update(last_success=now())
        self.mail = enqueue(self.person, "daily", str(t.date()))
        with self.captureOnCommitCallbacks(execute=True):
            deliver(self.mail.pk)
        self.mail.refresh_from_db()
        self.assertEqual(self.mail.state, "sent")
        self.grant = Consent(
            self.workspace.pk, self.person.pk, self.person.generation, "daily", self.monitor.pk,
            self.monitor.generation, "T00000001", "C00000001", t, t+timedelta(hours=1),
        )
        self.sink = Mock(return_value={"ok": True, "channel": self.grant.channel})
        route = (self.workspace.pk, self.monitor.pk, self.monitor.generation,
                 self.grant.team, self.grant.channel)
        self.config = dict(
            FLOW_SLACK_SANDBOX=True, FLOW_SLACK_TRANSPORT=self.sink,
            FLOW_SLACK_CONSENTS=(self.grant,),
            FLOW_SLACK_CHANNELS={(self.workspace.pk, self.grant.team, self.grant.channel)},
            FLOW_SLACK_EVIDENCE={(*route, str(i).zfill(64)) for i in (1, 2)},
        )

    def capture(self, **changes):
        with self.settings(**{**self.config, **changes}):
            return dispatch(self.mail.pk)

    def test_capture_preserves_privacy_and_meter(self):
        self.assertEqual(dispatch(self.mail.pk), "disabled")
        self.assertEqual(self.capture(TEST=False), "disabled")
        self.assertEqual(self.capture(), "captured")
        self.assertEqual(self.capture(), "duplicate")
        self.sink.assert_called_once()
        team, payload = self.sink.call_args.args
        self.assertEqual(team, self.grant.team)
        self.assertEqual(payload["channel"], self.grant.channel)
        self.assertFalse(payload["mrkdwn"])
        self.assertIn("ويكيبيديا", payload["text"])
        self.assertIn("+7", payload["text"])
        for private in (self.user.email, self.workspace.name, str(self.person.unsubscribe), "https://"):
            self.assertNotIn(private, str(payload))
        self.assertEqual(Receipt.objects.count(), 1)
        self.assertTrue(Audit.objects.filter(workspace=self.workspace, action="slack.sandbox.captured").exists())

    def test_no_route_from_email_consent(self):
        for options in (
            dict(FLOW_SLACK_EVIDENCE=set()), dict(FLOW_SLACK_CONSENTS=()),
            dict(FLOW_SLACK_CHANNELS=set()), dict(FLOW_PUBLIC_DATA=False),
            dict(FLOW_SLACK_CONSENTS=(self.grant, self.grant)),
        ):
            self.assertEqual(self.capture(**options), "suppressed")
        for change in (
            dict(workspace=uuid4()), dict(membership=self.person.pk+1), dict(generation=uuid4()),
            dict(kind="weekly"), dict(team="T00000002"), dict(channel="C00000002"),
            dict(channel="https://invalid.example/"), dict(expires=now()-timedelta(days=1)),
            dict(issued=now()), dict(monitor_generation=uuid4()),
        ):
            grant = replace(self.grant, **change)
            self.assertEqual(self.capture(FLOW_SLACK_CONSENTS=(grant,)), "suppressed")
        self.sink.assert_not_called()

    def test_membership_and_preference_withdrawal(self):
        person = Membership.objects.filter(pk=self.person.pk)
        person.update(digest="off")
        self.assertEqual(self.capture(), "suppressed")
        person.update(digest="daily", role="client")
        self.assertEqual(self.capture(), "suppressed")
        person.update(role="owner", generation=uuid4())
        self.assertEqual(self.capture(), "suppressed")
        self.sink.assert_not_called()

    def test_monitor_and_evidence_withdrawal(self):
        monitor = Monitor.objects.filter(pk=self.monitor.pk)
        monitor.update(paused=True)
        self.assertEqual(self.capture(), "suppressed")
        monitor.update(paused=False)
        Snapshot.objects.filter(value=5).update(expires=now())
        self.assertEqual(self.capture(), "suppressed")
        monitor.delete()
        self.assertEqual(self.capture(), "suppressed")
        self.sink.assert_not_called()

    def test_failed_scan_and_unsettled_report(self):
        Receipt.objects.update(settled=False)
        self.assertEqual(self.capture(), "suppressed")
        Receipt.objects.update(settled=True)
        Scan.objects.create(workspace=self.workspace, monitor=self.monitor, outcome="failed")
        self.assertEqual(self.capture(), "suppressed")
        self.sink.assert_not_called()

    def test_ambiguous_capture_never_retries(self):
        self.sink.side_effect = TimeoutError()
        self.assertEqual(self.capture(), "uncertain")
        self.assertEqual(self.capture(), "duplicate")
        self.sink.assert_called_once()
        self.assertEqual(Delivery.objects.get(kind="slack").state, "uncertain")
