import json
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from itertools import islice
import unicodedata
from urllib.parse import quote, urljoin
from xml.etree.ElementTree import ParseError

import requests
from bs4 import BeautifulSoup
from defusedxml.ElementTree import fromstring

from collector.adapters.ittefaq import parse_listing
from collector.core import NEWS, SM, Publisher, article_meta, canonical, category, clean, news_xml, stamp, trailing_id
from collector.feeds import collect_with_rss, is_restricted

INDEX = "https://bd-news.com/source/"
DHAKA = timezone(timedelta(hours=6))

def recent(value, now):
    return value and now-timedelta(hours=24)<datetime.fromisoformat(value)<=now

def channel24_time(value):
    if not isinstance(value, str):
        return None
    try:
        local = datetime.strptime(value, "%A, %d %B %Y, %H:%M")
        return local.replace(tzinfo=DHAKA).astimezone(timezone.utc).isoformat()
    except ValueError:
        return None

def headline_key(title):
    return "".join(c for c in unicodedata.normalize("NFC", title).casefold()
                   if c.isalnum() or unicodedata.category(c).startswith("M"))

def match_dated_headlines(originals, listing, now):
    links, times = defaultdict(set), defaultdict(set)
    for url, title in originals:
        links[headline_key(title)].add((url, title))
    soup = BeautifulSoup(listing, "html.parser")
    for story in soup.select("article.story"):
        title, clock = story.select_one("h2.hl a"), story.select_one("time[datetime]")
        if title and clock:
            publication = stamp(clock["datetime"])
            if recent(publication, now):
                times[headline_key(title.get_text(" ", strip=True))].add(publication)
    records = []
    for key in links.keys() & times.keys():
        if not key or len(links[key])!=1 or len(times[key])!=1:
            continue
        url, title = next(iter(links[key]))
        records.append(dict(url=url, external_id=trailing_id(url), headline=title, category=category(url),
            language="bn", published_at=next(iter(times[key])), publication_day=None,
            description=None, image_url=None, source_updated_at=None))
    return records

def channel24(known, maximum):
    api = Publisher("backoffice.channel24bd.tv")
    now = datetime.now(timezone.utc)
    rows = {}
    cursor = ""
    try:
        for _ in range(4):
            payload = json.loads(api.get("https://backoffice.channel24bd.tv/api/v2/latest?limit=50" + cursor))
            items = payload.get("latest_data")
            if not isinstance(items, list) or not items:
                break
            reached_older_stories = False
            for item in items:
                article_id = item.get("ContentID")
                section = item.get("Slug") or ""
                headline = clean(item.get("ContentHeading"), 1000)
                published = channel24_time(item.get("create_date"))
                if type(article_id) is not int or article_id <= 0 or not headline or not published:
                    continue
                if not recent(published, now):
                    reached_older_stories |= datetime.fromisoformat(published) <= now
                    continue
                if not re.fullmatch(r"[a-z0-9-]+", section):
                    continue
                slug = quote(item.get("URLAlies") or "", safe="")
                url = f"https://www.channel24bd.tv/{section}/article/{article_id}/{slug}".rstrip("/")
                rows[article_id] = dict(url=url, external_id=str(article_id), headline=headline,
                                        category=category(url), language="bn", published_at=published,
                                        publication_day=None, description=None, image_url=None,
                                        source_updated_at=channel24_time(item.get("updated_date")))
            last_id = items[-1].get("ContentID")
            if reached_older_stories or len(items) < 50 or type(last_id) is not int:
                break
            next_cursor = f"&lastContentID={last_id}"
            if cursor == next_cursor:
                break
            cursor = next_cursor
    except (ValueError, requests.RequestException) as error:
        if rows:
            return list(rows.values()), [str(error)]
    if rows:
        return list(rows.values()), []
    client = Publisher("channel24bd.tv")
    root = fromstring(client.get("https://www.channel24bd.tv/news-sitemap.xml"))
    originals = [(canonical(node.findtext(SM+"loc")), clean(node.findtext(f"{NEWS}news/{NEWS}title"),1000))
                 for node in root if node.findtext(SM+"loc") and node.findtext(f"{NEWS}news/{NEWS}title")]
    return indexed_dates(originals,"channel-24",client)

def indexed_dates(originals, slug, client):
    originals = [(url,title) for url,title in originals if title and client.owns(url) and trailing_id(url)]
    rows = match_dated_headlines(originals, Publisher("bd-news.com").get(INDEX+slug+"/"), datetime.now(timezone.utc))
    if not rows:
        raise ValueError("No unambiguous recent publication times from BD News matched publisher headlines")
    return rows, []

def fetch_details(client, urls, known, maximum):
    rows, errors = [], []
    now = datetime.now(timezone.utc)
    pending = (url for url in dict.fromkeys(urls) if url not in known)
    for url in islice(pending,maximum):
        try:
            row = article_meta(client.get(url,2_000_000),url,client,trailing_id,None)
            if recent(row["published_at"],now):
                row["discovery_url"] = url
                row["discovery_version"] = row["published_at"]
                rows.append(row)
            elif row["published_at"]:
                break
        except (ValueError, requests.RequestException) as error:
            if is_restricted(error):
                raise
            errors.append(str(error))
    return rows, errors

def rtv(known, maximum):
    home = "https://rtvonline.com"
    client = Publisher("rtvonline.com")
    soup = BeautifulSoup(client.get(home+"/all-news"), "html.parser")
    urls = [canonical(urljoin(home,a["href"])) for a in soup.select('a[href]') if a["href"].startswith(home+"/") and trailing_id(a["href"])]
    return fetch_details(client,urls,known,maximum)

def newage(known, maximum):
    home = "https://www.newagebd.net"
    client = Publisher("newagebd.net")
    try:
        root = fromstring(client.get(home+"/news-sitemap/1.xml"))
        urls = [canonical(node.findtext(SM+"loc")) for node in root if (node.findtext(SM+"loc") or "").startswith(home+"/post/")]
        rows, errors = fetch_details(client,urls,known,maximum)
        if rows or (urls and all(url in known for url in urls)):
            return rows,errors
    except (ValueError, ParseError, requests.RequestException) as error:
        if isinstance(error, requests.HTTPError) and error.response is not None:
            path = error.response.url or ""
            resource = "robots.txt" if path.endswith("/robots.txt") else "publisher content"
            errors = [f"Publisher returned HTTP {error.response.status_code} for {resource}"]
        else:
            errors = [str(error)]
    fallback = parse_listing(Publisher("bd-news.com").get(INDEX+"new-age/"), publisher_host="newagebd.net", language="en")
    if fallback:
        return fallback,[]
    return [],errors+["BD News supplied no dated original New Age links"]

def tribune(known, maximum):
    home = "https://www.dhakatribune.com"
    client = Publisher("dhakatribune.com")
    try:
        rows, errors = collect_with_rss(client,lambda: (news_xml(client.get(home+"/news-sitemap.xml"),client,trailing_id),[]),
                                       (home+"/feed/",),trailing_id,"en")
        if rows:
            return rows,errors
    except (ValueError, ParseError, requests.RequestException):
        pass
    rows = parse_listing(Publisher("bd-news.com").get(INDEX+"dhaka-tribune/"), publisher_host="dhakatribune.com", language="en")
    if not rows:
        raise ValueError("Dhaka Tribune collection and BD News fallback returned no usable original links")
    return rows,[]
