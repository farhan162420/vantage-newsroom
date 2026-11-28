import re
from datetime import datetime, timedelta, timezone
from time import monotonic
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from collector.core import Publisher, article_meta, canonical, sitemap_articles, stamp, trailing_id
from collector.feeds import collect_with_rss, is_restricted

HOME = "https://www.tbsnews.net"
RSS = tuple(f"{HOME}/{section}/rss.xml" for section in ("bangladesh", "world", "economy", "sports"))

def latest_links(html, client, known, now):
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select(".view-content .card-title a[href]")
    if not cards:
        raise ValueError("The TBS latest page contained no article cards")
    unseen, changed = {}, {}
    for card in soup.select(".view-content .card"):
        link = card.select_one(".card-title a[href]")
        if not link:
            continue
        try:
            url = canonical(urljoin(HOME, link["href"]))
            if not client.owns(url) or not trailing_id(url):
                continue
        except ValueError:
            continue
        previous = stamp(known.get(url))
        if previous is None:
            unseen[url] = None
            continue
        label = card.select_one(".date")
        age = re.fullmatch(r"(\d+)m|now|just now", label.get_text(strip=True), re.I) if label else None
        if age:
            observed = now - timedelta(minutes=int(age[1] or 0))
            if observed > datetime.fromisoformat(previous) + timedelta(minutes=2):
                changed[url] = None
    return [*unseen, *changed]

def collect_latest(client, known, maximum):
    deadline = monotonic() + 220
    now = datetime.now(timezone.utc)
    html = client.get(HOME + "/latest")
    rows, errors = [], []
    for url in latest_links(html, client, known, now)[:maximum]:
        if monotonic() >= deadline:
            break
        try:
            item = article_meta(client.get(url, 2_000_000), url, client, trailing_id, None)
            if not item["published_at"]:
                errors.append("A TBS article lacked a publisher publication time")
                continue
            item["discovery_url"] = url
            item["discovery_version"] = datetime.now(timezone.utc).isoformat()
            rows.append(item)
        except (ValueError, requests.RequestException) as error:
            errors.append(str(error))
            if is_restricted(error):
                break
    return rows, errors

def collect(known, maximum):
    client = Publisher("tbsnews.net")
    try:
        return collect_latest(client, known, maximum)
    except (ValueError, requests.RequestException) as error:
        if is_restricted(error):
            raise
        return collect_with_rss(client, lambda: sitemap_articles(client, HOME, known, maximum, trailing_id),
                                RSS, trailing_id, "en")
