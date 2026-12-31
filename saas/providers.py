"""Bounded, read-only evidence adapters. The worker owns consent, leases and storage."""
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from http.client import HTTPSConnection, HTTPException
import json
import re
import unicodedata
from urllib.parse import quote, unquote, urlencode, urlsplit

_AGENT = "Flowstack/3.0 (https://github.com/TheHalfmoon/Flowstack) Python-http.client"
_MAX_BYTES = 128 * 1024
_COUNT_MAX = 2**53 - 1


class ProviderError(ValueError):
    """Fixed, customer-safe diagnostics. A positive retry_after is a minimum in seconds."""

    def __init__(self, reason, retry_after=0):
        super().__init__(reason)
        self.retry_after = retry_after


def _require(condition):
    if not condition:
        raise ProviderError("Invalid provider response")


def _now():
    return datetime.now(timezone.utc)


def _cooldown(value):
    if value and re.fullmatch("[0-9]{1,9}", value):
        return max(60, int(value))
    try:
        return max(60, int((parsedate_to_datetime(value) - _now()).total_seconds()) + 1)
    except (TypeError, ValueError, OverflowError):
        return 86400


def _unique(pairs):
    result = dict(pairs)
    _require(len(pairs) == len(result))
    return result


def _read(host, path):
    """No redirects, cookies, credentials in URLs, or implicit retries."""
    connection = HTTPSConnection(host, timeout=9)
    try:
        accept = "application/sparql-results+json" if host == "query-next.wikidata.org" else "application/json"
        connection.request("GET", path, headers={"User-Agent": _AGENT, "Accept": accept})
        with connection.getresponse() as response:
            if response.status in (429, 503):
                raise ProviderError("Provider deferred", _cooldown(response.getheader("Retry-After")))
            if response.status != 200:
                raise ProviderError("Provider unavailable")
            _require(response.headers.get_content_type() in ("application/json", "application/sparql-results+json"))
            data = response.read(_MAX_BYTES + 1)
            _require(len(data) <= _MAX_BYTES)
            packet = json.loads(data.decode(), object_pairs_hook=_unique)
            _require(type(packet) is dict)
            return packet
    except ProviderError:
        raise
    except (OSError, HTTPException, ValueError, RecursionError):
        raise ProviderError("Provider read failed") from None
    finally:
        connection.close()


def _plain(value, limit):
    return (isinstance(value, str) and 0 < len(value) <= limit and value == value.strip()
            and all(c.isprintable() for c in value))


def _topic(target):
    if not _plain(target, 104):
        raise ProviderError("Invalid article target")
    lang, _, title = target.partition(":")
    title = unicodedata.normalize("NFC", title).replace(" ", "_")
    if (lang not in ("en", "ar") or not re.fullmatch(r"[\w().,'&+!-]{1,100}", title)
            or title in (".", "..") or not any(c.isalpha() for c in title)):
        raise ProviderError("Invalid article target")
    return lang, title[0].upper() + title[1:]


def _pageviews(target, today):
    lang, title = _topic(target)
    project = lang + ".wikipedia"
    page = quote(title, safe="")
    start, end = today - timedelta(days=7), today - timedelta(days=1)
    path = (f"/api/rest_v1/metrics/pageviews/per-article/{project}.org/all-access/user/"
            f"{page}/daily/{start:%Y%m%d}/{end:%Y%m%d}")
    items = _read("wikimedia.org", path)["items"]
    _require(type(items) is list and 0 < len(items) <= 7)
    rows = {}
    for item in items:
        stamp = item["timestamp"]
        _require(re.fullmatch("[0-9]{8}00", stamp))
        day = datetime.strptime(stamp, "%Y%m%d%H").date()
        count = item["views"]
        _require(start <= day <= end and day not in rows and item["article"] == title
                 and item["project"] == project and item["granularity"] == "daily"
                 and item["access"] == "all-access" and item["agent"] == "user"
                 and type(count) is int and 0 <= count <= _COUNT_MAX)
        key = sha256(f"{project}/{title}/{stamp}".encode()).hexdigest()
        rows[day] = dict(id=f"wm-{key}", title=title.replace("_", " "),
                         url=f"https://{project}.org/wiki/{page}",
                         published_at=f"{day}T00:00:00Z", metric="pageviews", value=count)
    if max(rows) < end - timedelta(days=1):
        raise ProviderError("Stale provider data")
    return [rows[d] for d in sorted(rows)]


def fetch(provider, target):
    """Provider codes are a closed allowlist. No credentials or trust flags come from tenants."""
    if provider != "wikimedia":
        raise ProviderError("Provider disabled")
    try:
        return _pageviews(target, _now().date())
    except ProviderError:
        raise
    except (TypeError, ValueError, OverflowError, KeyError, AttributeError):
        raise ProviderError("Invalid provider response") from None


def company_domain(value, *, fixture=False):
    """Validate locally before allocating a trial. No DNS or provider lookup."""
    import idna

    if (not isinstance(value, str) or not 0 < len(value) <= 253 or
            any(not c.isprintable() and c not in "\u200c\u200d" for c in value)):
        raise ProviderError("Invalid company domain")
    try:
        name = idna.encode(value, uts46=True, std3_rules=True).decode("ascii").lower()
    except UnicodeError:
        raise ProviderError("Invalid company domain") from None
    parts = name.split(".")
    if (len(name) > 253 or len(parts) < 2 or
            not re.fullmatch(r"[a-z]{2,63}|xn--[a-z0-9-]{1,59}", parts[-1])):
        raise ProviderError("Invalid company domain")
    if parts[-1] in {"localhost", "example", "local", "internal", "test", "onion"} or (
            parts[-1] == "invalid" and not fixture):
        raise ProviderError("Invalid company domain")
    return name


def _domain(value):
    name = company_domain(value)
    return name.removeprefix("www.") if name.count(".") >= 2 else name


_PEERS = """SELECT DISTINCT ?item ?site ?name ?industry ?page WHERE {
  { SELECT DISTINCT ?item ?sector WHERE {
    { SELECT DISTINCT ?seed ?sector WHERE {
      VALUES ?website { SITES }
      ?seed wdt:P856 ?website ; wdt:P452 ?sector .
    } LIMIT 8 }
    ?item wdt:P452 ?sector .
    FILTER (?item != ?seed)
  } LIMIT 800 }
  ?item wdt:P856 ?site ; rdfs:label ?name .
  ?sector rdfs:label ?industry .
  ?page schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> .
  FILTER (lang(?name) = "en" && lang(?industry) = "en")
  FILTER NOT EXISTS { ?item wdt:P576 ?end }
} LIMIT 64"""


def discover(domain):
    """Call only with explicit permission to disclose a public business domain to WDQS."""
    name = _domain(domain)
    sites = " ".join(f"<{scheme}://{prefix}{name}{suffix}>"
                     for scheme in ("https", "http") for prefix in ("", "www.") for suffix in ("", "/"))
    params = urlencode({"query": _PEERS.replace("SITES", sites), "timeout": "6s"})
    doc = _read("query-next.wikidata.org", "/sparql?" + params)
    seen_domains, seen_items, result = {name}, set(), []
    try:
        bindings = doc["results"]["bindings"]
        _require(type(bindings) is list and len(bindings) <= 64)
        for binding in bindings:
            entity, site, label, industry, page = (binding[k]["value"] for k in
                                                    ("item", "site", "name", "industry", "page"))
            item = re.fullmatch(r"https?://www\.wikidata\.org/entity/(Q[1-9][0-9]{0,14})", entity)
            article = re.fullmatch(r"https://en\.wikipedia\.org/wiki/([^/?#]+)", page)
            _require(item and article and _plain(label, 256) and _plain(industry, 256))
            try:
                site_url = urlsplit(site)
                if site_url.scheme not in ("https", "http"):
                    continue
                candidate = _domain(site_url.hostname)
                _, title = _topic("en:" + unquote(article[1], errors="strict"))
            except ValueError:
                continue
            if candidate in seen_domains or item[1] in seen_items:
                continue
            result.append(dict(name=label, domain=candidate, industry=industry,
                               source="https://www.wikidata.org/wiki/" + item[1], target="en:" + title))
            seen_items.add(item[1])
            seen_domains.add(candidate)
            if len(result) == 8:
                break
        if bindings and not result:
            raise ProviderError("No usable company matches")
        return result
    except ProviderError:
        raise
    except (TypeError, ValueError, KeyError, AttributeError):
        raise ProviderError("Invalid provider response") from None


# Deliberately unreachable through fetch. Supply an authenticated GET transport only
# after separate rights, storage, deletion and credential reviews for the use case.
def _youtube(channel, read):
    """Return up to ten public uploads, without inferring Shorts or computing scores."""
    _require(isinstance(channel, str) and re.fullmatch(r"UC[\w-]{22}", channel, re.ASCII))

    def listing(resource, part, **params):
        path = "/youtube/v3/" + resource + "?" + urlencode(dict(part=part, **params))
        items = read("www.googleapis.com", path)["items"]
        _require(type(items) is list and len(items) <= 10)
        return items

    channels = listing("channels", "contentDetails", id=channel)
    _require(len(channels) == 1 and channels[0]["id"] == channel)
    playlist = channels[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    _require(re.fullmatch(r"[\w-]{1,80}", playlist, re.ASCII))
    uploads = listing("playlistItems", "contentDetails", playlistId=playlist, maxResults=10)
    ids = [x["contentDetails"]["videoId"] for x in uploads]
    _require(all(re.fullmatch(r"[\w-]{11}", i, re.ASCII) for i in ids) and len(set(ids)) == len(ids))
    if not ids:
        return []
    rows, seen = [], set()
    for item in listing("videos", "snippet,statistics,status", id=",".join(ids)):
        key, snippet = item["id"], item["snippet"]
        _require(key in ids and key not in seen and snippet["channelId"] == channel
                 and item["status"]["privacyStatus"] == "public")
        seen.add(key)
        title, count, published = snippet["title"], item["statistics"]["viewCount"], snippet["publishedAt"]
        _require(_plain(title, 256) and re.fullmatch("[0-9]{1,16}", count) and int(count) <= _COUNT_MAX)
        _require(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", published))
        _require(datetime.fromisoformat(published.replace("Z", "+00:00")) <= _now())
        rows.append(dict(id=key, title=title, url="https://www.youtube.com/watch?v=" + key,
                         published_at=published, metric="views", value=int(count)))
    return rows


def _meta_ads(page_id, country, read):
    """One active Ad Library page in one EU market. No creative or snapshot tokens."""
    _require(isinstance(page_id, str) and re.fullmatch("[1-9][0-9]{0,20}", page_id))
    _require(country in "AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE".split())
    params = urlencode(dict(search_page_ids=json.dumps([page_id]), ad_type="ALL", ad_active_status="ACTIVE",
                            ad_reached_countries=json.dumps([country]), fields="id,page_id,page_name", limit=10))
    ads = read("graph.facebook.com", "/v27.0/ads_archive?" + params)["data"]
    _require(type(ads) is list and len(ads) <= 10)
    rows, seen = [], set()
    for ad in ads:
        key, label = ad["id"], ad["page_name"]
        _require(ad["page_id"] == page_id and re.fullmatch("[1-9][0-9]{0,24}", key)
                 and key not in seen and _plain(label, 128))
        seen.add(key)
        rows.append(dict(id=key, title=label, url="https://www.facebook.com/ads/library/?id=" + key,
                         published_at=None, metric="active_ad", value=1))
    return rows
