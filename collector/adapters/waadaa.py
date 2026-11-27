from collector.core import Publisher, news_xml
from collector.feeds import collect_with_rss

HOME = "https://www.dailywaadaa.com"

def collect(known, maximum):
    client = Publisher("dailywaadaa.com")
    identify = lambda url: None
    return collect_with_rss(client, lambda: (news_xml(client.get(HOME+"/news_sitemap.xml"), client, identify), []),
                            (HOME+"/feed",), identify, "en")
