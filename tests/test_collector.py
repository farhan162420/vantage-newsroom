from pathlib import Path
import unittest

from collector.core import Publisher, article_meta, canonical, news_xml, stamp, trailing_id
from collector.adapters.star import dates

FIXTURES = Path(__file__).parent / "fixtures"

class CollectorTests(unittest.TestCase):
    def test_tracking_and_canonicalization(self):
        self.assertEqual(canonical("https://www.tbsnews.net/article/?a=2&utm_source=test#anchor"), "https://www.tbsnews.net/article?a=2")
        with self.assertRaises(ValueError):
            canonical("https://editor:secret@www.tbsnews.net/article")

    def test_bengali_sitemap(self):
        articles = news_xml((FIXTURES / "news.xml").read_bytes(), Publisher("prothomalo.com"), lambda _: "example", check_freshness=False)
        self.assertEqual(articles[0]["headline"], "বাংলা শিরোনাম")
        self.assertEqual(articles[0]["published_at"], "2026-11-27T14:00:00+00:00")
        self.assertEqual(articles[0]["category"], "Bangladesh")
        self.assertNotIn("utm", articles[0]["url"])

    def test_article_metadata_and_incomplete_date(self):
        article = article_meta((FIXTURES / "article.html").read_bytes(),
            "https://www.thedailystar.net/news/local/fixture-12345",
            Publisher("thedailystar.net"), trailing_id, None, dates)
        self.assertEqual(article["external_id"], "12345")
        self.assertEqual(article["publication_day"], "2026-11-28")
        self.assertIsNone(article["published_at"])
        self.assertEqual(article["source_updated_at"], "2026-11-27T19:56:00+00:00")
        self.assertEqual(article["description"], "Fixture description")

    def test_dates_without_time_zone_or_time_are_not_invented(self):
        self.assertIsNone(stamp("2026-11-27"))
        self.assertIsNone(stamp("2026-11-27T20:00:00"))
        self.assertEqual(stamp("2026-11-27T20:00:00Z"), stamp("2026-11-27T20:00:00+00:00"))
