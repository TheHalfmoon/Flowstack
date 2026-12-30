from unittest.mock import patch
from datetime import timedelta
from django.test import TestCase, override_settings
from django.utils.timezone import now
from . import channels, tracking, jobs
from .test_core import identity
from .services import start, execute
from .models import Signal, Receipt


XML = b"""<rss><channel><item><link>https://creativecommons.org/a/?tracking=drop</link>
<title>New campaign</title><pubDate>Mon, 17 Mar 2025 15:00:00 +0000</pubDate>
</item></channel></rss>"""


@override_settings(FLOW_PUBLIC_DATA=True)
class ChannelTests(TestCase):
    def setUp(self):
        self.user = identity("press")
        self.ws = start(self.user, "Ink", "ink.invalid")
        self.host = "creativecommons.org"
        self.follow = tracking.follow(self.user, self.ws.pk, "news", self.host, 24)

    def test_source_and_provenance(self):
        row, = channels.published(self.host, lambda host: XML)
        self.assertIsNone(row["value"])
        self.assertEqual(row["format"], "announcement")
        self.assertEqual(row["url"], "https://creativecommons.org/a/")
        for invalid in (b"<!DOCTYPE rss><rss/>", b"broken", b"x"*(channels.MAX_BYTES+1)):
            with self.assertRaises(ValueError):
                channels.published(self.host, lambda host: invalid)
        self.assertEqual(channels.published(self.host, lambda host: XML.replace(
            b"creativecommons.org", b"invalid.example")), [])

    def test_refresh_citations_and_withdrawal(self):
        with patch.object(channels, "collect", side_effect=lambda _: channels.published(self.host, lambda h: XML)):
            self.assertEqual(jobs.scan(self.follow.pk), "ok")
            self.assertEqual(jobs.scan(self.follow.pk), "skipped")
            self.follow.refresh_from_db()
            self.follow.due = now()+timedelta(seconds=-2)
            self.follow.save()
            self.assertEqual(jobs.scan(self.follow.pk), "ok")
        record = Signal.objects.get()
        self.assertEqual(Receipt.objects.filter(settled=True).count(), 2)
        other = start(identity("other"), "Other", "other.invalid")
        self.assertEqual(tracking.active(other), [])
        cards = execute(self.user, self.ws.pk, "monitor_changes", {"language":"ar"}, "c", "web")
        self.assertIn(record.ref, cards["evidence"])
        self.assertIn("عنوان منشور", cards["items"][0]["reason"])
        self.assertIn(record.ref, jobs.letter(self.ws.membership_set.get(), "daily")[1])
        jobs.stop(self.user, self.ws.pk, self.follow.pk)
        self.assertFalse(Signal.objects.exists())

    def test_revocation_and_invalid_grant(self):
        with self.assertRaises(ValueError):
            tracking.follow(self.user, self.ws.pk, "news", "elsewhere.invalid", 24)
        with patch.object(channels, "collect", return_value=channels.published(self.host, lambda h: XML)):
            with patch.object(channels, "permitted", return_value=False):
                self.assertEqual(jobs.scan(self.follow.pk), "failed")
        self.assertFalse(Signal.objects.exists())
        self.assertFalse(Receipt.objects.exists())
