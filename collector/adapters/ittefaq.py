from xml.etree.ElementTree import ParseError

import requests

from collector.core import Publisher, news_xml, trailing_id
from collector.feeds import is_restricted, rss_articles

HOME = "https://www.ittefaq.com.bd"

def collect(known, maximum):
    client = Publisher("ittefaq.com.bd")
    try:
        rows = rss_articles(client, HOME+"/feed/", trailing_id, "bn")
        if rows:
            return rows, []
    except (ValueError, ParseError, requests.RequestException) as error:
        if is_restricted(error):
            raise
    return news_xml(client.get(HOME+"/news-sitemap.xml"), client, trailing_id), []
