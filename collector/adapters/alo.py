from urllib.parse import urlsplit
from collector.core import Publisher, news_xml
from collector.feeds import collect_with_rss

HOME = "https://www.prothomalo.com"

def collect(known, maximum):
    client = Publisher("prothomalo.com")
    identify = lambda url: urlsplit(url).path.rsplit("/",1)[-1]
    return collect_with_rss(client, lambda: (news_xml(client.get(HOME+"/news_sitemap.xml"), client, identify), []),
                            (HOME+"/feed",), identify, "bn")
