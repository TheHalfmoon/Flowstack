from datetime import timedelta
from unittest.mock import patch

from django.core import mail
from django.test import TestCase, override_settings
from django.utils.timezone import now
from allauth.account.models import EmailAddress

from . import reportfollow as follow
from .models import ReportFollow
from .rights import personal, drop_user
from .test_core import identity


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class ReportFollowTests(TestCase):
    def setUp(self):
        self.owner = identity("reader")
        self.client.force_login(self.owner)
        self.url = follow.ROOT + "updates/"
        self.data = {"action": "follow", "agree": "yes"}

    def start(self):
        for _ in range(2):
            self.assertEqual(self.client.post(self.url, self.data).status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        row = ReportFollow.objects.get()
        self.assertIsNone(row.confirmed)
        link = follow.ROOT + f"confirm/{row.nonce}/"
        self.assertIn(link, mail.outbox[0].body)
        return link

    def test_confirmation_then_one_update(self):
        for language in ("ar", "en"):
            self.assertContains(self.client.get(follow.ROOT + "?lang=" + language), 'id="updates"')
        self.assertFalse(ReportFollow.objects.exists())
        self.assertEqual(self.client.post(self.url, {"action": "follow"}).status_code, 403)
        link = self.start()
        self.assertEqual(self.client.get(link).status_code, 200)
        self.assertFalse(follow.notify(self.owner.pk))
        self.assertEqual(self.client.post(link, {"confirm": "yes"}).status_code, 302)
        self.assertEqual(self.client.post(link, {"confirm": "yes"}).status_code, 404)
        self.assertFalse(follow.notify(self.owner.pk))
        with patch.object(follow, "issue", return_value=follow.issue() + timedelta(days=1)):
            self.assertTrue(follow.notify(self.owner.pk))
            self.assertFalse(follow.notify(self.owner.pk))
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn("#updates", mail.outbox[-1].body)
        with override_settings(EMAIL_BACKEND="disabled"):
            self.client.post(self.url, {"action": "stop"})
        with patch.object(follow, "issue", return_value=follow.issue() + timedelta(days=2)):
            self.assertFalse(follow.notify(self.owner.pk))
        exported, = personal(self.owner)["report_updates"]
        self.assertTrue(exported["revoked"])
        self.assertNotIn("nonce", exported)
        drop_user(self.owner)
        self.assertFalse(ReportFollow.objects.exists())

    def test_expiry_binding_and_verification(self):
        link = self.start()
        self.client.force_login(identity("otherreader"))
        self.assertEqual(self.client.post(link, {"confirm": "yes"}).status_code, 404)
        self.client.force_login(self.owner)
        ReportFollow.objects.update(expires=now() - timedelta(seconds=1))
        self.assertEqual(self.client.post(link, {"confirm": "yes"}).status_code, 404)
        EmailAddress.objects.filter(user=self.owner).update(verified=False)
        self.assertEqual(self.client.post(self.url, self.data).status_code, 403)
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend", EMAIL_HOST="example.invalid")
    def test_disabled_without_private_mail(self):
        self.assertEqual(self.client.post(self.url, self.data).status_code, 403)
        self.assertFalse(ReportFollow.objects.exists())
