"""Offline service contracts only. Never load real credentials or call a provider."""
from datetime import datetime, timezone
from email.message import Message
import json
import os
from unittest import TestCase
from unittest.mock import Mock, patch

from saas import social as s

NOW = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
DATE = "2026-01-01T00:00:00Z"
CHANNEL = "UC" + "a" * 22
VIDEO = "v" * 11
TARGETS = dict(youtube=CHANNEL, youtube_shorts=CHANNEL, tiktok="author_123", instagram="brand",
               facebook="123", meta_ads="DE:123", google_ads="1234567890", linkedin="123",
               x="123", reddit="example")


def permission(code):
    return dict(provider=code, target=TARGETS[code], workspace="one", token="test-only",
                developer_token="offline-test-only",
                expires_at="2026-12-30T20:00:00Z", scope=s._SCOPE[code], retention_hours=24,
                permissions=dict(display=True, store=True, derive=True, no_charge=True,
                                 audited_exception=True, written_commercial=True),
                approval_ref="offline example", operator="example", ig_user_id="456")


def responses():
    video = dict(id=VIDEO, status=dict(privacyStatus="public"), statistics=dict(viewCount="9"),
                 snippet=dict(channelId=CHANNEL, title="New", publishedAt=DATE))
    tt = dict(id="222", title="Example", create_time=1704067200,
              share_url="https://www.tiktok.com/@author/video/222?tracking=omit", view_count=10)
    ig = dict(id="345", timestamp=DATE, media_type="IMAGE", caption="مثال",
              permalink="https://www.instagram.com/p/EXAMPLE/")
    org = dict(id="urn:li:share:555", visibility="PUBLIC", author="urn:li:organization:123",
               publishedAt=1704067200000, lifecycleState="PUBLISHED", commentary="News")
    reddit = dict(id="abc", title="Example", subreddit="example", author="anon", subreddit_type="public",
                  created_utc=1704067200, hide_score=False, score=2)
    return {
        "youtube": [
            dict(items=[dict(id=CHANNEL, contentDetails=dict(relatedPlaylists=dict(uploads="list")))]),
            dict(items=[dict(contentDetails=dict(videoId=VIDEO))]), dict(items=[video])],
        "youtube_shorts": [dict(columnHeaders=[dict(name=k) for k in ("video", "creatorContentType", "views")],
                               rows=[[VIDEO, "SHORTS", 5], ["z"*11, "VIDEO", 1000]]), dict(items=[video])],
        "tiktok": [dict(error=dict(code="ok"), data=dict(user=dict(open_id="author_123"))),
                   dict(error=dict(code="ok"), data=dict(videos=[tt]))],
        "instagram": [dict(business_discovery=dict(username="brand", media=dict(data=[ig])))],
        "facebook": [dict(data=[{"id": "123_99", "message": "Example", "from": {"id": "123"}, "created_time": DATE}])],
        "meta_ads": [dict(data=[dict(id="56", page_id="123", page_name="Example", ad_snapshot_url="discard")])],
        "google_ads": [dict(results=[dict(customer=dict(id="1234567890"), adGroup=dict(id="55"),
                            adGroupAd=dict(ad=dict(id="3", type="RESPONSIVE_SEARCH_AD")), metrics=dict(impressions="32"))])],
        "x": [dict(includes=dict(users=[dict(id="123", protected=False)]),
                   data=[dict(id="89", author_id="123", text="Example", created_at=DATE, public_metrics=dict(like_count=0))])],
        "linkedin": [dict(elements=[org])],
        "reddit": [dict(kind="Listing", data=dict(children=[dict(kind="t3", data=reddit)]))],
    }


class SocialTests(TestCase):
    def setUp(self):
        self.enterContext(patch.object(s.base, "_now", return_value=NOW))
        self.enterContext(patch.dict(os.environ, {"FLOW_SOCIAL_GRANTS": "[]"}))
        self.connection = self.enterContext(patch.object(s, "HTTPSConnection"))

    def authorize(self, *grants):
        os.environ["FLOW_SOCIAL_GRANTS"] = json.dumps(grants)

    def collect(self, code, pages):
        self.authorize(permission(code))
        self.transport = Mock(side_effect=pages)
        return s.collect(code, TARGETS[code], read=self.transport, workspace="one")

    def test_official_contracts_and_metadata(self):
        expected = dict(youtube=9, youtube_shorts=5, tiktok=10, instagram=None, facebook=None,
                        meta_ads=1, google_ads=32, x=0, linkedin=None, reddit=2)
        self.assertEqual(set(s.SUPPORTED), expected.keys())
        for name, pages in responses().items():
            with self.subTest(provider=name):
                row, = self.collect(name, pages)
                self.assertEqual(row["value"], expected[name])
                self.assertEqual(row["provider"], name)
                self.assertEqual(row["target"], TARGETS[name])
                self.assertEqual(row["expires_at"], "2026-12-30T20:00:00Z")
                self.assertTrue(row["url"].startswith("https://"))
                self.assertNotIn("discard", str(row))
                self.assertNotIn("tracking", str(row))
                self.assertNotIn("test-only", str(self.transport.call_args_list))
                self.assertEqual(self.transport.call_args_list[0].args[0], s._HOSTS[name])
                self.assertEqual(len(pages), self.transport.call_count)
        self.connection.assert_not_called()

    def test_missing_rights_invalid_targets_and_scope(self):
        self.assertFalse(s.enabled("facebook", "123", "one"))
        for p, target in TARGETS.items():
            self.assertFalse(s.valid_target(p, "https://example.invalid/"))
            g = permission(p)
            self.authorize(g)
            self.assertTrue(s.enabled(p, target, "one"))
            self.assertFalse(s.enabled(p, target, "two"))
            self.assertFalse(s.enabled(p, target))
            for key in ("display", "store", "derive", "no_charge"):
                self.authorize(dict(g, permissions={**g["permissions"], key: False}))
                self.assertFalse(s.enabled(p, target, "one"))
            for changes in (dict(approval_ref=""), dict(scope="other"), dict(retention_hours=25), dict(expires_at=DATE)):
                self.authorize(dict(g, **changes))
                with self.assertRaises(s.ProviderError):
                    s.collect(p, target, workspace="one")
            self.authorize(g, g)
            self.assertFalse(s.enabled(p, target, "one"))
        self.connection.assert_not_called()

    def test_google_requires_private_developer_token(self):
        grant = permission("google_ads")
        del grant["developer_token"]
        self.authorize(grant)
        self.assertFalse(s.enabled("google_ads", grant["target"], "one"))
        self.connection.assert_not_called()

    def test_revoke_during_request(self):
        self.authorize(permission("tiktok"))
        def revoke(*args, **kw):
            self.authorize()
            return responses()["tiktok"][0]
        read = Mock(side_effect=revoke)
        with self.assertRaises(s.ProviderError):
            s.collect("tiktok", TARGETS["tiktok"], read=read, workspace="one")
        read.assert_called_once()

    def test_no_cross_account_or_private_posts(self):
        data = responses()
        data["tiktok"][0]["data"]["user"]["open_id"] = "other"
        data["x"][0]["includes"]["users"][0]["protected"] = True
        data["facebook"][0]["data"][0]["from"]["id"] = "999"
        data["google_ads"][0]["results"][0]["customer"]["id"] = "9"
        for code in ("tiktok", "x", "facebook", "google_ads"):
            with self.assertRaises(s.ProviderError):
                self.collect(code, data[code])
        data["linkedin"][0]["elements"][0]["visibility"] = "CONNECTIONS"
        data["reddit"][0]["data"]["children"][0]["data"]["subreddit_type"] = "private"
        data["youtube_shorts"][1]["items"][0]["status"]["privacyStatus"] = "private"
        for code in ("linkedin", "reddit", "youtube_shorts"):
            self.assertEqual(self.collect(code, data[code]), [])

    def test_malformed_and_duplicate_pages_fail_closed(self):
        for code in TARGETS:
            with self.assertRaises(s.ProviderError):
                self.collect(code, [{"error": {"message": "private"}}])
        ads = responses()["meta_ads"]
        ads[0]["data"] *= 2
        with self.assertRaises(s.ProviderError):
            self.collect("meta_ads", ads)
        data = responses()["instagram"]
        data[0]["business_discovery"]["media"]["data"][0]["permalink"] = "https://unrelated.invalid/"
        with self.assertRaises(s.ProviderError):
            self.collect("instagram", data)

    def test_auth_header_only_and_status_handling(self):
        self.authorize(permission("google_ads"))
        response = self.connection.return_value.getresponse.return_value.__enter__.return_value
        response.status = 200
        response.headers = Message()
        response.headers["Content-Type"] = "application/json"
        response.read.return_value = json.dumps(responses()["google_ads"][0]).encode()
        args = ("google_ads", TARGETS["google_ads"])
        row, = s.collect(*args, workspace="one")
        self.assertEqual(row["id"], "55~3")
        call_args = self.connection.return_value.request.call_args
        self.assertEqual(call_args.args[0], "POST")
        self.assertNotIn("test-only", str(call_args.args))
        self.assertEqual(call_args.kwargs["headers"]["Authorization"], "Bearer test-only")
        self.assertEqual(call_args.kwargs["headers"]["developer-token"], "offline-test-only")
        self.assertNotIn("offline-test-only", str(row))
        response.status = 429
        response.getheader.return_value = "123"
        with self.assertRaises(s.ProviderError) as caught:
            s.collect(*args, workspace="one")
        self.assertEqual(caught.exception.retry_after, 123)
        response.status = 302
        with self.assertRaises(s.ProviderError):
            s.collect(*args, workspace="one")
        self.assertEqual(self.connection.return_value.request.call_count, 3)
