from datetime import datetime, timezone
from unittest import TestCase
from unittest.mock import patch

from collector.adapters import ittefaq
from collector.core import Publisher


class LatestNewsTest(TestCase):
    def test_uses_original_links_and_publisher_timestamps(self):
        now = datetime(2026, 12, 2, 9, tzinfo=timezone.utc)

        def card(url, published):
            return f'''<div class="each content_type_news">
              <h2 class="title"><a class="link_overlay" href="{url}">সর্বশেষ খবর</a></h2>
              <span class="time" data-published="{published}"
                data-modified="2026-12-02T14:24:01+06:00">১ মিনিট আগে</span></div>'''

        fresh = card("/812345/story?utm_source=latest", "2026-12-02T14:23:14+06:00")
        html = fresh + fresh + card("/812346/old", "2026-12-01T13:00:00+06:00")
        html += card("https://example.com/812347/story", "2026-12-02T14:23:14+06:00")
        parse = ittefaq.parse_latest_news
        with (
            patch.object(ittefaq, "parse_latest_news", side_effect=lambda data, publisher: parse(data, publisher, now)),
            patch.object(Publisher, "get", return_value=html) as get,
        ):
            rows, errors = ittefaq.collect({}, 16)
        get.assert_called_once_with(ittefaq.LATEST_NEWS)
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["url"], "https://www.ittefaq.com.bd/812345/story")
        self.assertEqual(rows[0]["published_at"], "2026-12-02T08:23:14+00:00")
        self.assertEqual(rows[0]["source_updated_at"], "2026-12-02T08:24:01+00:00")
