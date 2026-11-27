from collector.core import Publisher, news_xml, trailing_id
from collector.feeds import collect_with_rss

HOME = "https://www.ittefaq.com.bd"

def collect(known, maximum):
    client = Publisher("ittefaq.com.bd")
    identify = trailing_id
    return collect_with_rss(client, lambda: (news_xml(client.get(HOME+"/news-sitemap.xml"), client, identify), []),
                            (HOME+"/feed/",), identify, "bn")
