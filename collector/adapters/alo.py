from urllib.parse import urlsplit
from collector.core import Publisher, news_xml
def collect(known, maximum):
    client = Publisher("prothomalo.com")
    return news_xml(client.get("https://www.prothomalo.com/news_sitemap.xml"), client, lambda url: urlsplit(url).path.rsplit("/",1)[-1]), []
