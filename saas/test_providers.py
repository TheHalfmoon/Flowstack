"""Offline only. Public network checks are separate opt-in maintenance actions."""
from datetime import datetime, timezone
from email.message import Message
import json
from unittest import TestCase
from unittest.mock import Mock, patch

from saas import providers as p


NOW = datetime(2026, 12, 30, 10, tzinfo=timezone.utc)
DAY = dict(project="en.wikipedia", article="Example", timestamp="2026122900",
           views=42, granularity="daily", agent="user", access="all-access")


class ProviderTests(TestCase):
    def setUp(self):
        self.clock = patch.object(p, "_now", return_value=NOW)
        self.clock.start()
        self.addCleanup(self.clock.stop)
        self.connection = patch.object(p, "HTTPSConnection")
        self.http = self.connection.start()
        self.addCleanup(self.connection.stop)
        self.response = self.http.return_value.getresponse.return_value.__enter__.return_value
        self.response.status = 200
        self.response.headers = Message()
        self.response.headers["Content-Type"] = "application/json"
        self.response.read.return_value = json.dumps({"items": [DAY]}).encode()

    def test_pageviews_and_time_range(self):
        row, = p.fetch("wikimedia", "en:example")
        self.http.assert_called_once_with("wikimedia.org", timeout=9)
        request = self.http.return_value.request.call_args
        self.assertTrue(request.args[1].endswith("/en.wikipedia.org/all-access/user/Example/daily/20261223/20261229"))
        self.assertIn("github.com/TheHalfmoon/Flowstack", request.kwargs["headers"]["User-Agent"])
        self.assertEqual(row, dict(id=row["id"], title="Example", url="https://en.wikipedia.org/wiki/Example",
                                   published_at="2026-12-29T00:00:00Z", metric="pageviews", value=42))
        self.assertTrue(row["id"].startswith("wm-"))

    def test_stable_identity_and_missing_days(self):
        earlier = dict(DAY, timestamp="2026122300", views=0)
        with patch.object(p, "_read", return_value={"items": [DAY, earlier]}):
            before = p.fetch("wikimedia", "en:Example")
        with patch.object(p, "_read", return_value={"items": [dict(DAY, views=43)]}):
            after, = p.fetch("wikimedia", "en:Example")
        self.assertEqual([row["value"] for row in before], [0, 42])
        self.assertNotEqual(before[0]["id"], before[1]["id"])
        self.assertEqual(before[1]["id"], after["id"])

    def test_arabic_article_is_encoded(self):
        with patch.object(p, "_read", return_value={"items": [dict(DAY, article="مثال", project="ar.wikipedia")]}) as get:
            row, = p.fetch("wikimedia", "ar:مثال")
        self.assertIn("ar.wikipedia.org/wiki/%", row["url"])
        self.assertIn("ar.wikipedia.org/all-access/user/%", get.call_args.args[1])

    def test_domain_matching_boundaries(self):
        self.assertEqual(p._domain("WWW.COM"), "www.com")
        self.assertEqual(p._domain("www.site.sa"), "site.sa")
        self.assertEqual(p._domain("کتاب\u200cها.ir"), "xn--mgbacg1m8wy53l.ir")
        for bad in ("a\u200cb.com", "some.invalid", "abc.test", "site.local", "x.onion"):
            with self.assertRaises(p.ProviderError):
                p.company_domain(bad)
            with self.assertRaises(p.ProviderError):
                p.discover(bad)
        self.http.assert_not_called()

    def test_disallowed_before_read(self):
        for name in ("youtube", "meta_ads", "other"):
            with self.assertRaises(p.ProviderError):
                p.fetch(name, "en:Example")
        for topic in ("", "en:..", "en:abc/def", "en:https://example.org", "ar:%20", "en:\n", None):
            with self.assertRaises(p.ProviderError):
                p.fetch("wikimedia", topic)
        for domain in ("a.b.", "127.0.0.1", "a.com/", "a.com>}", "a b.com", "a.local", "https://a.com"):
            with self.assertRaises(p.ProviderError):
                p.discover(domain)
        self.http.assert_not_called()

    def test_no_partial_or_fabricated_counts(self):
        for items in ([], [DAY, DAY], [dict(DAY, timestamp="2026122400")], [dict(DAY, views=True)],
                      [dict(DAY, views=-1)], [dict(DAY, article="Other")], [dict(DAY, agent="spider")],
                      [dict(DAY, timestamp="2026123000")], [DAY, {}], [dict(DAY, timestamp="2026122901")]):
            with patch.object(p, "_read", return_value={"items": items}), self.assertRaises(p.ProviderError):
                p.fetch("wikimedia", "en:Example")

    def test_limits_and_errors_are_sanitized(self):
        for payload in (b'{"items":[],"items":[]}', b"x" * 131073, b"private"):
            self.response.read.return_value = payload
            with self.assertRaises(p.ProviderError) as caught:
                p.fetch("wikimedia", "en:Example")
            self.assertNotIn("private", str(caught.exception))
        self.response.status = 302
        with self.assertRaises(p.ProviderError):
            p.fetch("wikimedia", "en:Example")
        self.assertEqual(self.http.return_value.request.call_count, 4)
        self.http.return_value.request.side_effect = TimeoutError("private")
        with self.assertRaisesRegex(p.ProviderError, "^Provider read failed$"):
            p.fetch("wikimedia", "en:Example")
        self.http.return_value.close.assert_called()

    def test_defer(self):
        self.response.status = 429
        for header, delay in (("300", 300), (None, 86400), ("Wed, 30 Dec 2026 11:00:00 GMT", 3601)):
            self.response.getheader.return_value = header
            with self.assertRaises(p.ProviderError) as caught:
                p.fetch("wikimedia", "en:Example")
            self.assertEqual(caught.exception.retry_after, delay)

    def test_peer_dedup_and_no_navigation(self):
        row = {k: dict(value=v) for k, v in dict(item="http://www.wikidata.org/entity/Q123",
               site="https://www.peer.com/about", name="Candidate", industry="Example",
               page="https://en.wikipedia.org/wiki/Candidate").items()}
        with patch.object(p, "_read", return_value={"results": {"bindings": [row, row]}}) as read:
            candidate, = p.discover("WWW.Company.com")
        self.assertEqual(candidate, dict(name="Candidate", domain="peer.com", industry="Example",
                                         source="https://www.wikidata.org/wiki/Q123", target="en:Candidate"))
        self.assertEqual(read.call_args.args[0], "query-next.wikidata.org")
        self.assertIn("company.com", read.call_args.args[1])
        with patch.object(p, "_read", return_value={"results": {"bindings": []}}):
            self.assertEqual(p.discover("company.com"), [])
        self.http.assert_not_called()

    def test_youtube_offline(self):
        channel = "UC" + "a" * 22
        video = dict(id="a" * 11, snippet=dict(channelId=channel, title="Example", publishedAt="2026-01-01T00:00:00Z"),
                     status=dict(privacyStatus="public"), statistics=dict(viewCount="123"))
        pages = [dict(items=[dict(id=channel, contentDetails=dict(relatedPlaylists=dict(uploads="uploads")))]),
                 dict(items=[dict(contentDetails=dict(videoId=video["id"]))]), dict(items=[video])]
        read = Mock(side_effect=pages)
        item, = p._youtube(channel, read)
        self.assertEqual(item["value"], 123)
        self.assertEqual(item["metric"], "views")
        self.assertEqual(read.call_count, 3)
        video["status"]["privacyStatus"] = "private"
        with self.assertRaises(p.ProviderError):
            p._youtube(channel, Mock(side_effect=pages))

    def test_ad_library_offline(self):
        ad = dict(id="234", page_id="123", page_name="Example", ad_snapshot_url="private")
        read = Mock(return_value=dict(data=[ad]))
        item, = p._meta_ads("123", "DE", read)
        self.assertEqual(item["metric"], "active_ad")
        self.assertIsNone(item["published_at"])
        self.assertNotIn("private", str(item))
        with self.assertRaises(p.ProviderError):
            p._meta_ads("999", "DE", read)
        with self.assertRaises(p.ProviderError):
            p._meta_ads("123", "US", read)
