from datetime import datetime
from unittest import TestCase
from unittest.mock import patch

from collector.adapters import star
from collector.core import Publisher


class TodaysNewsTest(TestCase):
    def test_refresh_discovers_new_stories_without_repeating_cached_ones(self):
        now = datetime.fromisoformat("2026-11-28T20:15:00+06:00")
        client = Publisher("thedailystar.net")

        def listing(*entries):
            return '<div class="view-today-s-news">' + "".join(
                f'<div class="views-row"><h3 class="card-title"><a href="{url}">Example headline</a></h3>'
                f'<time datetime="{published}">just now</time></div>'
                for url, published in entries
            ) + "</div>"

        first = ("/news/first-12345", "2026-11-28T20:05:00+06:00")
        second = ("/news/second-12346", "2026-11-28T20:10:00+06:00")
        stale = ("/news/old-12347", "2026-11-27T18:00:00+06:00")
        foreign = ("https://example.com/news/foreign-12348", "2026-11-28T20:10:00+06:00")
        with patch.object(client, "get", side_effect=[
            listing(first), listing(first, second, second, stale, foreign), listing(second, first),
        ]) as get:
            initial, _ = star.todays_articles(client, {}, 16, now)
            self.assertEqual(initial[0]["published_at"], "2026-11-28T14:05:00+00:00")
            known = {row["discovery_url"]: row["discovery_version"] for row in initial}
            updates, _ = star.todays_articles(client, known, 16, now)
            self.assertEqual([row["external_id"] for row in updates], ["12346"])
            known.update({row["discovery_url"]: row["discovery_version"] for row in updates})
            self.assertEqual(star.todays_articles(client, known, 16, now), ([], []))
            self.assertEqual([call.args[0] for call in get.call_args_list], [star.TODAYS_NEWS] * 3)
