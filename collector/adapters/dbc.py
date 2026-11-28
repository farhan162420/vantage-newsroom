import json
import re
from datetime import datetime, timedelta, timezone

from collector.core import Publisher, category, clean, stamp

HOME = "https://dbcnews.tv"
API = "https://api.dbcnews.tv/v2/articles"
DHAKA = timezone(timedelta(hours=6))
DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
MONTHS = "জানুয়ারি ফেব্রুয়ারি মার্চ এপ্রিল মে জুন জুলাই আগস্ট সেপ্টেম্বর অক্টোবর নভেম্বর ডিসেম্বর".split()
SECTIONS = {"সারা বাংলা": "bangladesh", "জাতীয়": "bangladesh", "জাতীয়": "bangladesh", "বাণিজ্য": "business"}
PAGE_SIZE = 100


def publication_time(label, now, previous):
    if not isinstance(label, str):
        return None
    label = label.translate(DIGITS).strip()
    relative = re.fullmatch(r"(\d+)\s+(সেকেন্ড|মিনিট|ঘণ্টা|ঘন্টা)\s+আগে", label)
    if relative:
        count, unit = relative.groups()
        seconds = {"সেকেন্ড": 1, "মিনিট": 60, "ঘণ্টা": 3600, "ঘন্টা": 3600}
        return stamp(previous) or (now - timedelta(seconds=int(count) * seconds[unit])).isoformat()

    absolute = re.fullmatch(
        r"\S+\s+(\d+)\S*\s+(\S+)\s+(\d{4})\s+(\d{1,2}):(\d{2}):(\d{2})\s+(পূর্বাহ্ন|অপরাহ্ন)",
        label,
    )
    if absolute:
        day, month, year, hour, minute, second, period = absolute.groups()
        try:
            month = month.replace("য়", "য়")
            hour = int(hour) % 12 + (12 if period == "অপরাহ্ন" else 0)
            return datetime(int(year), MONTHS.index(month) + 1, int(day), hour, int(minute), int(second),
                            tzinfo=DHAKA).astimezone(timezone.utc).isoformat()
        except ValueError:
            return None
    return None


def collect(known, maximum):
    # This is the same public listing endpoint used by dbcnews.tv/articles.
    client = Publisher("api.dbcnews.tv")
    rows = {}
    missing_dates = 0
    for page in range(1, 5):
        payload = json.loads(client.get(f"{API}?page={page}&per-page={PAGE_SIZE}"))
        now = datetime.now(timezone.utc)
        articles = payload.get("data")
        if not isinstance(articles, list) or (page == 1 and not articles):
            raise ValueError("DBC listing returned no article data")
        reached_older_stories = False
        for story in articles:
            article_id = story.get("id")
            headline = clean(story.get("title"), 1000)
            if type(article_id) is not int or article_id <= 0 or not headline:
                continue
            url = f"{HOME}/articles/{article_id}"
            published = publication_time(story.get("formatted_date_time"), now, known.get(url))
            if not published:
                missing_dates += 1
                continue
            date = datetime.fromisoformat(published)
            if date <= now - timedelta(hours=26):
                reached_older_stories = True
                continue
            if date > now:
                continue
            section = (story.get("category") or "").split(",")[0].strip()
            rows[url] = dict(url=url, external_id=str(article_id), headline=headline,
                             category=category(url, SECTIONS.get(section, section)), language="bn",
                             published_at=published, publication_day=None, source_updated_at=None,
                             description=None, image_url=None, discovery_url=url, discovery_version=published)
        if reached_older_stories or len(articles) < PAGE_SIZE:
            break
    errors = [f"DBC listing supplied {missing_dates} unrecognized publication times"] if missing_dates else []
    return list(rows.values()), errors
