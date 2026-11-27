from collector.core import Publisher, sitemap_articles, trailing_id
from collector.feeds import collect_with_rss

HOME = "https://www.tbsnews.net"
RSS = tuple(f"{HOME}/{section}/rss.xml" for section in ("bangladesh", "world", "economy", "sports"))

def collect(known, maximum):
    client = Publisher("tbsnews.net")
    return collect_with_rss(client, lambda: sitemap_articles(client, HOME, known, maximum, trailing_id),
                            RSS, trailing_id, "en")
