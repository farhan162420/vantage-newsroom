from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

from collector.core import Publisher, canonical, category, clean, sitemap_articles, trailing_id, stamp
from collector.feeds import collect_with_rss, is_restricted

HOME = "https://www.thedailystar.net"
TODAYS_NEWS = HOME + "/todays-news"

def dates(soup):
    exact, day, edited = None, None, None
    for node in soup.select(".block-article-meta-block .normal-case"):
        key, _, value = node.get_text(" ", strip=True).partition(":")
        key = key.strip().lower()
        value = value.strip()
        try:
            parsed = datetime.strptime(value, "%d %B %Y, %H:%M").replace(tzinfo=ZoneInfo("Asia/Dhaka"))
            if key == "published":
                exact = stamp(parsed.isoformat())
            elif key == "updated":
                edited = stamp(parsed.isoformat())
        except ValueError:
            if key == "published":
                try:
                    day = datetime.strptime(value, "%d %B %Y").date().isoformat()
                except ValueError:
                    pass
    return exact, day, edited

def todays_articles(client, known, maximum, now=None):
    now = now or datetime.now(timezone.utc)
    soup = BeautifulSoup(client.get(TODAYS_NEWS), "html.parser")
    articles = {}
    for row in soup.select(".view-today-s-news .views-row"):
        link = row.select_one(".card-title a[href]")
        clock = row.select_one("time[datetime]")
        if not link or not clock:
            continue
        url = urljoin(TODAYS_NEWS, link["href"])
        headline = clean(link.get_text(" ", strip=True), 1000)
        try:
            if not headline or not client.owns(url):
                continue
            url = canonical(url)
            published = datetime.fromisoformat(clock["datetime"])
        except ValueError:
            continue
        article_id = trailing_id(url)
        if not article_id or published.tzinfo is None or not now - timedelta(hours=24) < published <= now:
            continue
        version = stamp(published.isoformat())
        articles.setdefault(article_id, dict(url=url, external_id=article_id, headline=headline,
            category=category(url), language="en", published_at=version, publication_day=None,
            description=None, image_url=None, source_updated_at=None,
            discovery_url=url, discovery_version=version))
    if not articles:
        raise ValueError("Today's News listing contained no articles published in the last 24 hours")
    pending = [article for article in articles.values()
        if article["discovery_version"] != stamp(known.get(article["url"]))]
    return sorted(pending, key=lambda article: article["published_at"], reverse=True)[:maximum], []


def collect(known, maximum):
    client = Publisher("thedailystar.net")
    try:
        return todays_articles(client, known, maximum)
    except (ValueError, requests.RequestException) as error:
        if is_restricted(error):
            raise
        articles, errors = collect_with_rss(client,
            lambda: sitemap_articles(client, HOME, known, maximum, trailing_id, dates),
            (HOME+"/news/rss.xml", HOME+"/top-news/rss.xml"), trailing_id, "en", supplement=True)
        return articles, [str(error), *errors]
