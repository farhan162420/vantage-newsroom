from datetime import datetime, timedelta, timezone
import logging
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from collector.core import Publisher, canonical, category, clean, stamp, trailing_id
from collector.feeds import is_restricted

LISTINGS = ("https://bd-news.com/latest/", "https://bd-news.com/source/ittefaq/")
LATEST_NEWS = "https://www.ittefaq.com.bd/latest-news"


def parse_latest_news(html, publisher, now=None):
    now = now or datetime.now(timezone.utc)
    articles = {}
    for card in BeautifulSoup(html, "html.parser").select(".each.content_type_news"):
        link = card.select_one("h2.title a.link_overlay[href]")
        clock = card.select_one(".time[data-published]")
        if link is None or clock is None:
            continue
        published_at = stamp(clock["data-published"])
        if not published_at or not now - timedelta(hours=24) < datetime.fromisoformat(published_at) <= now:
            continue
        try:
            url = canonical(urljoin(LATEST_NEWS, link["href"]))
            if not publisher.owns(url):
                continue
        except ValueError:
            continue
        identifier = trailing_id(url)
        headline = clean(link.get_text(" ", strip=True), 1000)
        if identifier and headline:
            modified = stamp(clock.get("data-modified"))
            articles.setdefault(identifier, dict(
                url=url, external_id=identifier, headline=headline, description=None,
                image_url=None, category=category(url), language="bn", published_at=published_at,
                publication_day=None, source_updated_at=modified,
                discovery_url=url, discovery_version=modified or published_at,
            ))
    return list(articles.values())

def parse_listing(html, now=None, *, publisher_host="ittefaq.com.bd", language="bn"):
    now = now or datetime.now(timezone.utc)
    publisher = Publisher(publisher_host)
    articles = {}
    soup = BeautifulSoup(html, "html.parser")
    for card in soup.select("article.story"):
        link = card.select_one("h2.hl a[href]")
        clock = card.select_one("time[datetime]")
        if link is None or clock is None:
            continue
        try:
            url = canonical(link["href"])
            if not publisher.owns(url) or not trailing_id(url):
                continue
            published_at = stamp(clock["datetime"])
            if not published_at or not now-timedelta(hours=24)<datetime.fromisoformat(published_at)<=now:
                continue
        except ValueError:
            continue
        headline = clean(link.get_text(" ", strip=True), 1000)
        if headline:
            articles[url] = dict(
                url=url, external_id=trailing_id(url), headline=headline, description=None,
                image_url=None, category=category(url, card.get("data-c", "")),
                language=card.get("data-l") if card.get("data-l") in {"bn","en"} else language,
                published_at=published_at, publication_day=None, source_updated_at=None,
            )
    return list(articles.values())

def collect(known, maximum):
    publisher = Publisher("ittefaq.com.bd")
    try:
        latest = parse_latest_news(publisher.get(LATEST_NEWS), publisher)
        if latest:
            return latest, []
        direct_error = "Ittefaq Latest News returned no eligible publication timestamps"
    except (ValueError, requests.RequestException) as error:
        direct_error = f"Ittefaq Latest News unavailable: {error}"

    logging.warning("%s. Trying the BD News fallback.", direct_error)
    client = Publisher("bd-news.com")
    articles, errors = {}, []
    direct_ids = {trailing_id(url) for url in known}
    for listing in LISTINGS:
        try:
            for story in parse_listing(client.get(listing)):
                identifier = story["external_id"]
                if identifier not in articles or story["published_at"] > articles[identifier]["published_at"]:
                    articles[identifier] = story
        except (ValueError, requests.RequestException) as error:
            errors.append(str(error))
            if is_restricted(error):
                break
    if not articles:
        errors.insert(0, direct_error)
        errors.append("BD News returned no Ittefaq links with eligible publication timestamps")
    return [story for identifier, story in articles.items() if identifier not in direct_ids], errors
