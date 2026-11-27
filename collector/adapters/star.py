from datetime import datetime
from zoneinfo import ZoneInfo
from collector.core import Publisher, sitemap_articles, trailing_id, stamp

from collector.feeds import collect_with_rss

HOME = "https://www.thedailystar.net"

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

def collect(known, maximum):
    client = Publisher("thedailystar.net")
    return collect_with_rss(client, lambda: sitemap_articles(client, HOME, known, maximum, trailing_id, dates),
                            (HOME+"/news/rss.xml", HOME+"/top-news/rss.xml"), trailing_id, "en",
                            supplement=True)
