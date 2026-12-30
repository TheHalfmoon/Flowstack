"""Bounded, grant-scoped reads from official social APIs. No scraping or publishing."""
from datetime import datetime, timedelta, timezone
from http.client import HTTPException, HTTPSConnection
from hashlib import sha256
import json
import os
import re
from urllib.parse import urlencode, urlsplit

from . import providers as base

ProviderError = base.ProviderError
_NUMBER = r"[1-9][0-9]{0,20}"
_CHANNEL = r"UC[a-zA-Z0-9_-]{22}"
_EU = "AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE".split()
_TARGETS = {
    "tiktok": r"[a-zA-Z0-9_-]{1,100}",
    "instagram": r"[a-zA-Z0-9_](?:[a-zA-Z0-9_.]{0,28}[a-zA-Z0-9_])?",
    "facebook": _NUMBER, "meta_ads": r"(?:" + "|".join(_EU) + "):" + _NUMBER,
    "google_ads": r"[0-9]{10}", "youtube": _CHANNEL, "youtube_shorts": _CHANNEL,
    "x": _NUMBER, "linkedin": _NUMBER, "reddit": r"[a-zA-Z0-9_]{2,21}",
}
SUPPORTED = tuple(_TARGETS)
_SCOPE = {
    "tiktok": "author", "instagram": "business_discovery", "facebook": "page",
    "meta_ads": "archive", "google_ads": "customer", "youtube": "public_channel",
    "youtube_shorts": "channel_owner", "x": "public_user", "linkedin": "organization_admin",
    "reddit": "public_community",
}
_HOSTS = {
    "tiktok": "open.tiktokapis.com", "instagram": "graph.facebook.com",
    "facebook": "graph.facebook.com", "meta_ads": "graph.facebook.com",
    "google_ads": "googleads.googleapis.com", "youtube": "www.googleapis.com",
    "youtube_shorts": "youtubeanalytics.googleapis.com", "x": "api.x.com",
    "linkedin": "api.linkedin.com", "reddit": "oauth.reddit.com",
}


def valid_target(provider, target):
    return (isinstance(provider, str) and provider in _TARGETS and isinstance(target, str)
            and re.fullmatch(_TARGETS[provider], target) is not None
            and ".." not in target and not (provider == "reddit" and target.lower() in ("all", "popular", "friends", "mod")))


def _require(condition):
    if not condition:
        raise ProviderError("Unexpected social data")


def _stamp(value):
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _date(value):
    _require(isinstance(value, str))
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    _require(result.tzinfo is not None)
    return result.astimezone(timezone.utc)


def _grant(provider, target, workspace):
    if workspace is None or not valid_target(provider, target):
        return None
    try:
        grants = json.loads(os.environ.get("FLOW_SOCIAL_GRANTS", "[]"), object_pairs_hook=base._unique)
        _require(type(grants) is list and 0 < len(grants) <= 256)
        match, = [g for g in grants if (g["workspace"], g["provider"], g["target"]) ==
                  (str(workspace), provider, target)]
        _require(re.fullmatch("[A-Za-z0-9_-]{1,64}", match["workspace"]))
        _require(match["scope"] == _SCOPE[provider])
        _require(base._plain(match["approval_ref"], 128))
        _require(re.fullmatch(r"[\x21-\x7e]{8,4096}", match["token"]))
        _require(type(match["retention_hours"]) is int and 1 <= match["retention_hours"] <= 24)
        _require(_date(match["expires_at"]) > base._now() + timedelta(seconds=60))
        rights = match["permissions"]
        _require(all(rights[key] is True for key in ("display", "derive", "store", "no_charge")))
        if provider in ("youtube", "youtube_shorts"):
            _require(rights["audited_exception"] is True)
        if provider in ("x", "reddit", "linkedin", "tiktok", "instagram", "facebook", "meta_ads"):
            _require(rights["written_commercial"] is True)
        if provider == "instagram":
            _require(re.fullmatch(_NUMBER, match["ig_user_id"]))
        if provider == "google_ads":
            _require(re.fullmatch(r"[a-zA-Z0-9_-]{8,128}", match["developer_token"]))
        if provider == "google_ads" and "manager" in match:
            _require(re.fullmatch("[0-9]{10}", match["manager"]))
        if provider == "reddit":
            _require(re.fullmatch("[A-Za-z0-9_-]{3,20}", match["operator"]))
        return match
    except (TypeError, KeyError, ValueError, OverflowError, RecursionError):
        return None


def _approval(grant):
    # Bind to a reviewed decision, never hash or persist the credential itself.
    terms = {k: grant.get(k) for k in (
        "workspace", "provider", "target", "scope", "approval_ref", "permissions",
        "expires_at", "retention_hours", "ig_user_id", "manager", "operator",
    )}
    return sha256(json.dumps(terms, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def approval(provider, target, workspace):
    grant = _grant(provider, target, workspace)
    return _approval(grant) if grant else None


def enabled(provider, target, workspace=None):
    """The host must also enforce membership and check each stored row's expiry."""
    return _grant(provider, target, workspace) is not None


def _https(host, path, *, method, body, headers):
    connection = HTTPSConnection(host, timeout=9)
    try:
        data = json.dumps(body).encode() if body is not None else None
        connection.request(method, path, body=data, headers=headers)
        with connection.getresponse() as response:
            if response.status in (429, 503):
                raise ProviderError("Social provider deferred", base._cooldown(response.getheader("Retry-After")))
            _require(response.status == 200 and response.headers.get_content_type() == "application/json")
            data = response.read(524289)
            _require(len(data) <= 524288)
            return json.loads(data.decode(), object_pairs_hook=base._unique)
    finally:
        connection.close()


def _request(grant, read):
    provider = grant["provider"]
    host = _HOSTS[provider]
    headers = {"Accept": "application/json", "User-Agent": base._AGENT}
    if read is None:
        headers["Authorization"] = "Bearer " + grant["token"]
        if provider == "google_ads":
            headers["developer-token"] = grant["developer_token"]
    if provider == "linkedin":
        headers.update({"LinkedIn-Version": "202611", "X-Restli-Protocol-Version": "2.0.0"})
    if provider == "google_ads" and "manager" in grant:
        headers["login-customer-id"] = grant["manager"]
    if provider == "reddit":
        headers["User-Agent"] = "web:flowstack:v3.1 (by /u/" + grant["operator"] + ")"

    def request(path, params=None, body=None, *, videos=False):
        _require(not videos or provider == "youtube_shorts")
        destination = "www.googleapis.com" if videos else host
        if grant != _grant(provider, grant["target"], grant["workspace"]):
            raise ProviderError("Social authorization changed")
        _require(path.startswith("/") and not path.startswith("//"))
        if params:
            path += "?" + urlencode(params)
        actual = dict(headers)
        if body is not None:
            actual["Content-Type"] = "application/json"
        doc = (_https if read is None else read)(destination, path, method="GET" if body is None else "POST",
                                                 body=body, headers=actual)
        _require(type(doc) is dict)
        if provider == "tiktok":
            _require(doc["error"]["code"] == "ok")
        else:
            _require("error" not in doc and not doc.get("errors"))
        return doc
    return request


def _items(items, limit=10):
    _require(type(items) is list and len(items) <= limit)
    return items


def _numeric(value):
    _require(isinstance(value, str) and re.fullmatch(_NUMBER, value))
    return value


def _unix(value, scale=1):
    _require(type(value) in (int, float) and value >= 0)
    return _stamp(datetime.fromtimestamp(value / scale, timezone.utc))


def _permalink(value, domain):
    _require(base._plain(value, 2048))
    url = urlsplit(value)
    _require(url.scheme == "https" and url.netloc in (domain, "www." + domain)
             and url.path.startswith("/") and not url.path.startswith("//") and "\\" not in url.path)
    return f"https://{url.netloc}{url.path}"


def _signal(key, title, url, kind, fmt, published=None, metric="published", value=None):
    _require(base._plain(key, 128) and base._plain(fmt, 64))
    _require(isinstance(title, str))
    label = " ".join(title.split())[:256].strip() or key
    _require(base._plain(label, 256))
    if isinstance(value, str) and re.fullmatch("[0-9]{1,16}", value):
        value = int(value)
    _require(value is None or (type(value) is int and 0 <= value <= 2**53 - 1))
    stamp = None
    if published is not None:
        date = _date(published)
        _require(date <= base._now())
        stamp = _stamp(date)
    return dict(id=key, kind=kind, title=label, format=fmt, url=url, published_at=stamp,
                metric=metric, value=value)


def _tiktok(target, request):
    identity = request("/v2/user/info/", {"fields": "open_id"})["data"]["user"]
    _require(identity["open_id"] == target)
    fields = "id,title,create_time,share_url,view_count"
    videos = request("/v2/video/list/", {"fields": fields}, {"max_count": 10})["data"]["videos"]
    for video in _items(videos):
        key = _numeric(video["id"])
        url = _permalink(video["share_url"], "tiktok.com")
        _require(url.rstrip("/").endswith("/video/" + key))
        yield _signal(key, video.get("title", ""), url, "video", "video",
                      _unix(video["create_time"]), "views", video.get("view_count"))


def _instagram(grant, request):
    target = grant["target"]
    fields = ("business_discovery.username(" + target +
              "){username,media.limit(10){id,caption,media_type,timestamp,permalink,like_count}}")
    report = request("/v27.0/" + grant["ig_user_id"], {"fields": fields})["business_discovery"]
    _require(report["username"].lower() == target.lower())
    for post in _items(report["media"]["data"]):
        kind = {"IMAGE": "image", "VIDEO": "video", "CAROUSEL_ALBUM": "carousel"}[post["media_type"]]
        yield _signal(_numeric(post["id"]), post.get("caption", ""), _permalink(post["permalink"], "instagram.com"),
                      kind, post["media_type"], post["timestamp"], "likes", post.get("like_count"))


def _facebook(target, request):
    params = {"fields": "id,message,created_time,from{id}", "limit": 10}
    posts = request(f"/v27.0/{target}/published_posts", params)["data"]
    for post in _items(posts):
        _require(post["from"]["id"] == target and re.fullmatch(target + r"_[0-9]{1,24}", post["id"]))
        url = f"https://www.facebook.com/{target}/posts/" + post["id"].split("_")[1]
        yield _signal(post["id"], post.get("message", ""), url,
                      "text", "page_post", post["created_time"])


def _shorts(target, request):
    end = base._now().date() - timedelta(days=1)
    packet = request("/v2/reports", {
        "ids": "channel==" + target, "dimensions": "video,creatorContentType",
        "metrics": "views", "sort": "-views", "maxResults": 200,
        "startDate": (end - timedelta(days=27)).isoformat(), "endDate": end.isoformat(),
    })
    _require([h["name"] for h in packet["columnHeaders"]] == ["video", "creatorContentType", "views"])
    selected = [r for r in _items(packet.get("rows", []), 200) if r[1] == "SHORTS"][:10]
    if not selected:
        return
    counts = {}
    for key, _, count in selected:
        _require(re.fullmatch(r"[\w-]{11}", key, re.ASCII) and key not in counts)
        counts[key] = count
    result = request("/youtube/v3/videos", {"id": ",".join(counts), "part": "snippet,status"}, videos=True)
    for item in _items(result["items"]):
        key = item["id"]
        _require(key in counts and item["snippet"]["channelId"] == target)
        if item["status"]["privacyStatus"] == "public":
            yield _signal(key, item["snippet"]["title"], "https://www.youtube.com/shorts/" + key,
                          "video", "SHORTS", item["snippet"]["publishedAt"], "views_28d", counts[key])


def _google_ads(target, request):
    query = ("SELECT customer.id, ad_group.id, ad_group_ad.ad.id, ad_group_ad.ad.type, "
             "ad_group_ad.ad.name, metrics.impressions FROM ad_group_ad "
             "WHERE segments.date DURING LAST_30_DAYS AND ad_group_ad.status = 'ENABLED' "
             "ORDER BY metrics.impressions DESC LIMIT 10")
    path = f"/v26/customers/{target}/googleAds:search"
    result = request(path, body={"query": query})
    _require("results" in result or result.get("fieldMask"))
    for entry in _items(result.get("results", [])):
        _require(entry["customer"]["id"] == target)
        ad = entry["adGroupAd"]["ad"]
        key = _numeric(entry["adGroup"]["id"]) + "~" + _numeric(ad["id"])
        yield _signal(key, ad.get("name", ""), "https://googleads.googleapis.com" + path,
                      "ad", ad["type"], None, "impressions_30d", entry.get("metrics", {}).get("impressions"))


def _x(target, request):
    packet = request(f"/2/users/{target}/tweets", {
        "max_results": 10, "exclude": "retweets,replies", "expansions": "author_id",
        "tweet.fields": "author_id,created_at,public_metrics,withheld,possibly_sensitive",
        "user.fields": "protected",
    })
    if packet.get("meta", {}).get("result_count") == 0 and not packet.get("data"):
        return
    author, = packet["includes"]["users"]
    _require(author["id"] == target and author["protected"] is False)
    for post in _items(packet["data"]):
        _require(post["author_id"] == target)
        if post.get("withheld") or post.get("possibly_sensitive"):
            continue
        key = _numeric(post["id"])
        yield _signal(key, post["text"], "https://x.com/i/status/" + key, "text", "post",
                      post["created_at"], "likes", post.get("public_metrics", {}).get("like_count"))


def _linkedin(target, request):
    author = "urn:li:organization:" + target
    params = {"author": author, "q": "author", "count": 10, "sortBy": "LAST_MODIFIED"}
    posts = request("/rest/posts", params)["elements"]
    for post in _items(posts):
        _require(post["author"] == author)
        if post["visibility"] != "PUBLIC" or post["lifecycleState"] != "PUBLISHED":
            continue
        key = post["id"]
        _require(re.fullmatch("urn:li:(share|ugcPost):[0-9]{1,24}", key))
        yield _signal(key, post.get("commentary", ""), "https://www.linkedin.com/feed/update/" + key + "/",
                      "text", "organization_post", _unix(post["publishedAt"], 1000))


def _reddit(target, request):
    packet = request("/r/" + target + "/new", {"limit": 10, "raw_json": 1})
    _require(packet["kind"] == "Listing")
    for child in _items(packet["data"]["children"]):
        post = child["data"]
        _require(child["kind"] == "t3" and post["subreddit"].lower() == target.lower())
        if (post.get("subreddit_type") != "public" or post.get("removed_by_category")
                or post.get("over_18") or post.get("quarantine") or post.get("author") in (None, "[deleted]")):
            continue
        key = post["id"]
        _require(re.fullmatch("[a-z0-9]{1,16}", key))
        url = "https://www.reddit.com/r/" + target + "/comments/" + key + "/"
        count = None if post.get("hide_score", True) else post.get("score")
        yield _signal(key, post["title"], url, "text", "submission", _unix(post["created_utc"]), "score", count)


def _signals(grant, request):
    provider, target = grant["provider"], grant["target"]
    if provider in ("youtube", "meta_ads"):
        def get(host, path):
            _require(host == _HOSTS[provider])
            return request(path)

        if provider == "youtube":
            rows = base._youtube(target, get)
            kind, fmt = "video", "upload"
        else:
            country, page = target.split(":")
            rows = base._meta_ads(page, country, get)
            kind, fmt = "ad", "active_archive_entry"
        for row in rows:
            yield _signal(row["id"], row["title"], row["url"], kind, fmt,
                          row["published_at"], row["metric"], row["value"])
    elif provider == "instagram":
        yield from _instagram(grant, request)
    else:
        reader = {"facebook": _facebook, "google_ads": _google_ads, "youtube_shorts": _shorts,
                  "tiktok": _tiktok, "reddit": _reddit, "linkedin": _linkedin, "x": _x}[provider]
        yield from reader(target, request)


def collect(provider, target, *, read=None, workspace=None, expected_approval=None):
    """One bounded batch. Test transports receive no bearer token. Hosts control all arguments."""
    grant = _grant(provider, target, workspace)
    if not grant or (expected_approval is not None and expected_approval != _approval(grant)):
        raise ProviderError("Social provider disabled")
    try:
        start = base._now()
        rows = list(_signals(grant, _request(grant, read)))
        _require(len(rows) <= 10 and len({row["id"] for row in rows}) == len(rows))
        if grant != _grant(provider, target, workspace):
            raise ProviderError("Social authorization changed")
        observed = _stamp(base._now())
        expires = min(_date(grant["expires_at"]), start + timedelta(hours=grant["retention_hours"]))
        return [dict(row, provider=provider, approval=_approval(grant), target=target, account=target.split(":")[-1],
                     observed_at=observed, expires_at=_stamp(expires)) for row in rows]
    except ProviderError:
        raise
    except (HTTPException, OSError, KeyError, IndexError, TypeError, ValueError, AttributeError,
            OverflowError, RecursionError):
        raise ProviderError("Social provider read failed") from None
