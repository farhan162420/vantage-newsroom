from collector.adapters.ittefaq import parse_listing
from collector.core import Publisher

LISTING = "https://bd-news.com/source/somoy-tv/"

def collect(known, maximum):
    html = Publisher("bd-news.com").get(LISTING)
    rows = parse_listing(html, publisher_host="somoynews.com.bd")
    if not rows:
        return [], ["Somoy direct collection blocked by Cloudflare; BD News supplied no dated original Somoy links"]
    return rows, []
