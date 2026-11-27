from collector.core import Publisher, news_xml
def collect(known, maximum):
    client = Publisher("dailywaadaa.com")
    return news_xml(client.get("https://www.dailywaadaa.com/news_sitemap.xml"), client, lambda url: None), []
