import unittest
from datetime import datetime, timezone

from collector.adapters.dbc import publication_time


class DbcDatesTest(unittest.TestCase):
    def test_bengali_relative_date_is_stable_across_refreshes(self):
        now = datetime(2026, 11, 28, 6, 20, tzinfo=timezone.utc)
        first = publication_time("৮ মিনিট আগে", now, None)
        self.assertEqual(first, "2026-11-28T06:12:00+00:00")
        self.assertEqual(publication_time("১ ঘন্টা আগে", now, first), first)

    def test_publisher_absolute_dates_use_dhaka_time(self):
        afternoon = publication_time("শুক্রবার ২৭শে নভেম্বর ২০২৬ ১২:১২:২০ অপরাহ্ন", None, None)
        midnight = publication_time("শুক্রবার ২৭শে নভেম্বর ২০২৬ ১২:০২:০০ পূর্বাহ্ন", None, None)
        self.assertEqual(afternoon, "2026-11-27T06:12:20+00:00")
        self.assertEqual(midnight, "2026-11-26T18:02:00+00:00")
