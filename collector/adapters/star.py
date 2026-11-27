from datetime import datetime
from zoneinfo import ZoneInfo
from collector.core import Publisher, sitemap_articles, trailing_id, stamp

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
    return sitemap_articles(Publisher("thedailystar.net"), "https://www.thedailystar.net", known, maximum, trailing_id, dates)
