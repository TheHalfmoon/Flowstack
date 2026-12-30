"""First-party news and consented platforms. No customer-supplied fetch URL."""
from datetime import timedelta, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from html import unescape
from http.client import HTTPSConnection, HTTPException
from urllib.parse import urlsplit
from xml.etree import ElementTree
import re
from django.utils.timezone import now
from .providers import _AGENT, _cooldown, ProviderError

FEEDS = {
    "creativecommons.org": ("Creative Commons", "https://creativecommons.org/licenses/by/4.0/"),
    "diff.wikimedia.org": ("Wikimedia Diff", "https://creativecommons.org/licenses/by-sa/4.0/"),
}
MAX_BYTES = 512 * 1024


def fetch(host):
    if host not in FEEDS:
        raise ProviderError("Unknown publication")
    conn = HTTPSConnection(host, timeout=9)
    try:
        conn.request("GET", "/feed/", headers={"User-Agent": _AGENT, "Accept": "application/rss+xml"})
        with conn.getresponse() as r:
            if r.status in (429, 503):
                raise ProviderError("Deferred", _cooldown(r.getheader("Retry-After")))
            if r.status != 200 or r.headers.get_content_type() not in (
                    "application/rss+xml", "application/xml", "text/xml"):
                raise ProviderError("Feed unavailable")
            return r.read(MAX_BYTES+1)
    except (OSError, HTTPException):
        raise ProviderError("Feed unavailable") from None
    finally:
        conn.close()


def headline_style(label):
    if "?" in label or "؟" in label:
        return "question"
    if re.search(r"\b(how to|guide|tutorial|learn|tips|how we)\b|خطوات|دليل|كيف", label, re.I):
        return "guide"
    if re.search(r"\b(launch|launches|introducing|announce\w*|release\w*|new|introduc\w+)\b|جديد|إطلاق", label, re.I):
        return "announcement"
    if re.search(r"\b(review|recap|report|results|annual|year in|retrospective|impact)\b|تقرير|نتائج", label, re.I):
        return "retrospective"
    if re.search(r"\b(conference|webinar|meetup|summit|workshop|editathon|festival|event)\b|مؤتمر|ندوة", label, re.I):
        return "event"
    return "story"


def published(host, read=fetch):
    """Retain title, attribution and canonical link. Never ingest article bodies."""
    if host not in FEEDS:
        raise ProviderError("Unknown publication")
    raw = read(host)
    if not raw or len(raw) > MAX_BYTES or b"\x00" in raw or b"<!DOCTYPE" in raw.upper():
        raise ProviderError("Invalid feed")
    try:
        doc = ElementTree.fromstring(raw.decode("utf8"))
        brand, license_url = FEEDS[host]
        stamp = now()
        entries = {}
        for item in doc.findall("./channel/item")[:40]:
            url = urlsplit(item.findtext("link") or "")
            if url.scheme != "https" or url.netloc != host or not url.path.startswith("/"):
                continue
            link = f"https://{host}{url.path}"
            title = " ".join(unescape(item.findtext("title") or "").split())
            if not title or len(title) > 256 or len(link) > 500:
                continue
            author = item.findtext("{http://purl.org/dc/elements/1.1/}creator") or brand
            day = parsedate_to_datetime(item.findtext("pubDate") or "")
            if not day.tzinfo or day > stamp:
                continue
            ref = sha256(link.encode()).hexdigest()
            entries[ref] = dict(provider="news", target=host, id=ref, account=brand, kind="text",
                url=link, title=title, metric="published", value=None, author=author.strip()[:120],
                license=license_url, format=headline_style(title), observed_at=stamp.isoformat(),
                published_at=day.astimezone(timezone.utc).isoformat(),
                expires_at=(stamp+timedelta(days=30)).isoformat())
        return list(entries.values())
    except (ElementTree.ParseError, TypeError, ValueError, OverflowError, AttributeError):
        raise ProviderError("Invalid feed") from None


def permitted(provider, target, workspace_id):
    if provider == "news":
        return target in FEEDS
    from . import social
    return social.enabled(provider, target, str(workspace_id))


def current(monitor):
    if monitor.provider == "news":
        return permitted(monitor.provider, monitor.target, monitor.workspace_id)
    from . import social
    return bool(monitor.approval and monitor.approval == social.approval(
        monitor.provider, monitor.target, str(monitor.workspace_id)))


def collect(monitor):
    if not current(monitor):
        raise ProviderError("Missing source permission")
    if monitor.provider == "news":
        return published(monitor.target)
    from . import social
    return social.collect(monitor.provider, monitor.target, workspace=str(monitor.workspace_id),
                          expected_approval=monitor.approval)
