from datetime import datetime, timezone
import unittest
from unittest.mock import Mock

import requests

from collector.core import Publisher, trailing_id
from collector.feeds import collect_with_rss, parse_rss

class FeedTests(unittest.TestCase):
    def test_accepts_only_recent_dated_original_links(self):
        client = Publisher("thedailystar.net")
        items = [
            ("https://www.thedailystar.net/news/live-13542?utm_source=rss", "Fri, 27 Nov 2026 23:00:00 +0000"),
            ("https://www.thedailystar.net/news/older-13543", "Thu, 26 Nov 2026 23:00:00 +0000"),
            ("https://www.thedailystar.net/news/invalid-13544", "invalid"),
            ("https://news.google.com/rss/articles/index", "Fri, 27 Nov 2026 23:00:00 +0000"),
        ]
        body = "".join(f"<item><title><a>পরীক্ষার শিরোনাম</a></title><link>{url}</link><pubDate>{date}</pubDate></item>" for url,date in items)
        data = ("<rss><channel>"+body+"</channel></rss>").encode()
        records = parse_rss(data, client, trailing_id, "bn", datetime(2026,11,28,tzinfo=timezone.utc))
        self.assertEqual(len(records),1)
        self.assertEqual(records[0]["headline"],"পরীক্ষার শিরোনাম")
        self.assertEqual(records[0]["url"],"https://www.thedailystar.net/news/live-13542")
        self.assertEqual(records[0]["published_at"],"2026-11-27T23:00:00+00:00")
        self.assertIsNone(records[0]["image_url"])
        self.assertIsNone(records[0]["description"])

    def test_respects_denial_and_does_not_probe_alternates(self):
        publisher = Mock()
        response = requests.Response()
        response.status_code = 403
        primary = Mock(side_effect=requests.HTTPError(response=response))
        with self.assertRaises(requests.HTTPError):
            collect_with_rss(publisher,primary,["https://example.com/feed"],trailing_id,"en")
        publisher.get.assert_not_called()

    def test_ittefaq_listing_uses_dated_original_links(self):
        from collector.adapters.ittefaq import parse_listing

        def card(url, date):
            return f'<article class="story" data-c="world" data-l="bn"><time datetime="{date}"></time><h2 class="hl"><a href="{url}">বিশ্বের সংবাদ</a></h2></article>'

        good = card("https://www.ittefaq.com.bd/823332/story?utm_source=bd-news", "2026-11-28T05:00:00+06:00")
        html = good + good + card("https://bd-news.com/823334/story", "2026-11-27T23:00:00Z") + card(
            "https://www.ittefaq.com.bd/823335/story", "2026-11-26T23:00:00Z"
        )
        rows = parse_listing(html, datetime(2026,11,28,tzinfo=timezone.utc))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["url"], "https://www.ittefaq.com.bd/823332/story")
        self.assertEqual(rows[0]["headline"], "বিশ্বের সংবাদ")
        self.assertEqual(rows[0]["published_at"], "2026-11-27T23:00:00+00:00")
        self.assertEqual(rows[0]["category"], "International")
        self.assertIsNone(rows[0]["image_url"])

    def test_index_matches_unique_original_title_and_publication_time(self):
        from collector.adapters.additional import match_dated_headlines

        listing = '<article class="story"><h2 class="hl"><a href="https://news.google.com/example">বাংলা খবর!</a></h2><time datetime="2026-11-27T23:00:00Z"></time></article>'
        url = "https://dbcnews.tv/articles/182173"
        original = (url, "বাংলা খবর")
        now = datetime(2026,11,28,tzinfo=timezone.utc)
        rows = match_dated_headlines([original], listing, now)
        self.assertEqual(rows[0]["url"], url)
        self.assertEqual(rows[0]["headline"], original[1])
        self.assertFalse(match_dated_headlines([original,("https://dbcnews.tv/articles/182174",original[1])], listing, now))
