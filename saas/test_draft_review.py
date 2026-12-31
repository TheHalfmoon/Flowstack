from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils.timezone import now

from .models import Delivery, DraftReview, Membership, PublishingPreference
from .rights import erase, portable
from .services import start
from .test_core import identity


class ReviewCalendar(TestCase):
    def setUp(self):
        self.owner = identity("calendar-owner")
        self.ws = start(self.owner, "Tea", "tea.invalid")
        self.url = f"/app/{self.ws.pk}/review/"
        self.client.force_login(self.owner)
        self.settings_data = dict(action="settings", revision=0, account="@tea", audience="private",
                                  disclosure="none", synthetic="no")
        self.draft = dict(action="schedule", revision=1, caption="إعلان <b>Tea</b>",
                          due=(now()+timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"))

    def send(self, data, code=302):
        self.assertEqual(self.client.post(self.url, data).status_code, code)

    def test_approval_revisions_cancellation_export_and_erase(self):
        for lang, text in (("en", "Publishing preferences"), ("ar", "تفضيلات النشر")):
            self.assertContains(self.client.get(self.url, {"lang": lang}), text)
        self.send(dict(self.draft, revision=0), 400)
        self.send(dict(self.settings_data, account=""), 400)
        self.send(self.settings_data)
        self.send(dict(self.draft, due="2001-01-01T00:00"), 400)
        self.send(self.draft)
        self.send(self.draft)
        item = DraftReview.objects.get()
        self.assertContains(self.client.get(self.url), "&lt;b&gt;Tea&lt;/b&gt;")
        approve = dict(action="approve", item=item.pk, revision=1, confirm="yes")
        self.send(dict(approve, confirm="no"), 403)
        self.send(approve)
        item.refresh_from_db()
        self.assertEqual(item.approved_revision, 1)
        self.send(dict(self.settings_data, revision=1, disclosure="paid"))
        item.refresh_from_db()
        self.assertIsNone(item.approved_revision)
        self.assertIsNone(item.approved_at)
        self.send(approve, 400)
        self.send(dict(approve, revision=2))
        report = portable(self.owner, self.ws.pk)
        self.assertEqual(report["publishing_preferences"]["disclosure"], "paid")
        self.assertEqual(report["draft_reviews"][0]["approved_revision"], 2)
        self.send(dict(action="cancel", item=item.pk, revision=2))
        self.send(dict(approve, revision=2), 404)
        self.send(dict(approve, revision=2, action="publish"), 400)
        item.refresh_from_db()
        self.assertIsNotNone(item.canceled_at)
        self.assertIsNone(item.approved_revision)
        self.assertFalse(Delivery.objects.exists())
        with patch("saas.rights.append_marker"):
            erase(self.owner, self.ws.pk)
        self.assertFalse(PublishingPreference.objects.exists())
        self.assertFalse(DraftReview.objects.exists())

    def test_workspace_roles_plan_and_scope(self):
        self.send(self.settings_data)
        other = identity("another-owner")
        second = start(other, "Other", "other.invalid")
        foreign = DraftReview.objects.create(workspace=second, caption="Foreign", due=now())
        self.send(dict(action="cancel", item=foreign.pk, revision=1), 404)
        self.assertNotContains(self.client.get(self.url), "Foreign")
        self.client.force_login(other)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        member = Membership.objects.create(workspace=self.ws, user=other, role="viewer")
        self.send(self.draft, 403)
        member.role = "editor"
        member.save()
        self.send(self.draft)
        self.send(dict(self.settings_data, revision=1), 403)
        item = DraftReview.objects.get(workspace=self.ws)
        self.send(dict(action="approve", revision=1, item=item.pk, confirm="yes"), 403)
        self.ws.state = "expired"
        self.ws.save()
        self.assertRedirects(self.client.post(self.url, dict(action="cancel", revision=1, item=item.pk)),
                             f"/app/{self.ws.pk}/", fetch_redirect_response=False)
        item.refresh_from_db()
        self.assertIsNone(item.canceled_at)
