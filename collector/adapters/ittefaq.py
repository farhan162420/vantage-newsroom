from collector.core import Publisher, news_xml, trailing_id
def collect(known, maximum):
    client = Publisher("ittefaq.com.bd")
    return news_xml(client.get("https://www.ittefaq.com.bd/news-sitemap.xml"), client, trailing_id), []
