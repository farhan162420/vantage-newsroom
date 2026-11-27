from collector.core import Publisher, sitemap_articles, trailing_id
def collect(known, maximum):
    return sitemap_articles(Publisher("tbsnews.net"), "https://www.tbsnews.net", known, maximum, trailing_id)
