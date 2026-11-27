from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from xml.etree.ElementTree import ParseError

import requests
from defusedxml.ElementTree import fromstring

from collector.core import Publisher, canonical, category, clean, stamp

def parse_rss(data, publisher, identify, language, now=None):
    """Return publication-time metadata from ordinary RSS 2.0 items."""
    now = now or datetime.now(timezone.utc)
    root = fromstring(data.lstrip(b"\xef\xbb\xbf").lstrip())
    if root.tag != "rss":
        raise ValueError("Endpoint did not return an RSS feed")
    articles = {}
    for item in root.findall("./channel/item"):
        url = item.findtext("link")
        title = item.find("title")
        headline = clean("".join(title.itertext()), 1000) if title is not None else None
        try:
            if not url or not headline or not publisher.owns(url):
                continue
            published = parsedate_to_datetime(item.findtext("pubDate") or "")
            if published.tzinfo is None or not now-timedelta(hours=24)<published<=now:
                continue
            url = canonical(url)
        except (TypeError, ValueError, OverflowError):
            continue
        articles[url] = {
            "url": url, "external_id": identify(url), "headline": headline,
            "category": category(url), "language": language, "published_at": stamp(published.isoformat()),
            "publication_day": None, "description": None, "image_url": None, "source_updated_at": None,
        }
    return list(articles.values())

def rss_articles(client, endpoint, identify, language, publisher=None):
    return parse_rss(client.get(endpoint), publisher or client, identify, language)

def is_restricted(error):
    code = getattr(getattr(error, "response", None), "status_code", None)
    message = str(error).lower()
    return code in (401, 403, 429) or any(text in message for text in ("robots.txt", "rate limit", "outside its configured domain"))

def collect_with_rss(client, primary, endpoints, identify, language, *, supplement=False):
    """Use the primary source first and fall back on fresh, permitted RSS."""
    try:
        articles, errors = primary()
        if any(reason in error.lower() for error in errors for reason in ("robots.txt", "rate limit", "403", "429")):
            return articles, errors
    except (ValueError, ParseError, requests.RequestException) as error:
        if is_restricted(error):
            raise
        articles, errors = [], [str(error)]
    if not supplement and (articles or not errors):
        return articles, errors
    by_url = {article["url"]: article for article in articles}
    feeds_succeeded = False
    failed_feeds = []
    for endpoint in endpoints:
        try:
            rows = rss_articles(client, endpoint, identify, language)
            feeds_succeeded = True
            for item in rows:
                article = by_url.get(item["url"])
                if article:
                    if not article["published_at"]:
                        article["published_at"] = item["published_at"]
                else:
                    by_url[item["url"]] = item
        except (ValueError, ParseError, requests.RequestException) as error:
            failed_feeds.append(str(error))
            if is_restricted(error):
                break
    if feeds_succeeded and by_url and not articles:
        return list(by_url.values()), []
    return list(by_url.values()), errors + (failed_feeds if not by_url else [])

def authorized_feeds(config, publisher, identify, language):
    """Read explicitly provisioned syndication feeds and require original publisher links."""
    results, errors = {}, []
    for endpoint in config:
        try:
            canonical(endpoint)
            client = Publisher(urlsplit(endpoint).hostname)
            for item in rss_articles(client, endpoint, identify, language, publisher):
                results[item["url"]] = item
        except (ValueError, ParseError, requests.RequestException) as error:
            errors.append(str(error))
            if is_restricted(error):
                break
    return list(results.values()), errors
