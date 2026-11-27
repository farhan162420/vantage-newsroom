import json
import re
import time
import unicodedata
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit, urlunsplit, parse_qsl, urlencode

import requests
from bs4 import BeautifulSoup
from defusedxml.ElementTree import fromstring
from protego import Protego

AGENT = "VantageNewsroom"
NEWS = "{http://www.google.com/schemas/sitemap-news/0.9}"
IMAGE = "{http://www.google.com/schemas/sitemap-image/1.1}"
SM = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
GROUPS = {
    "Politics": "politics রাজনীতি",
    "Business and Economy": "business economy worldbiz trade অর্থনীতি বাণিজ্য",
    "International": "world international global foreign-policy বিশ্ব আন্তর্জাতিক",
    "Entertainment": "entertainment showbiz বিনোদন",
    "Sports": "sports sport cricket football খেলা ক্রিকেট",
    "Technology": "tech technology science-tech প্রযুক্তি",
    "Education": "education campus শিক্ষা",
    "Lifestyle": "lifestyle life জীবনযাপন",
    "Bangladesh": "bangladesh national country crime-justice বাংলাদেশ জাতীয়",
}

def category(url, hint=""):
    parts = set(urlsplit(url).path.lower().split("/")[:-1] + [hint.lower()])
    return next((name for name, keys in GROUPS.items() if parts.intersection(keys.split())), "Other")

def clean(value, limit):
    if not isinstance(value, str):
        return None
    return " ".join(unicodedata.normalize("NFC", value or "").split())[:limit] or None

def stamp(value):
    if not isinstance(value, str) or len(value.strip()) <= 10:
        return None
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return result.astimezone(timezone.utc).isoformat() if result.tzinfo else None
    except ValueError:
        return None

def canonical(url):
    p = urlsplit(url)
    if p.scheme != "https" or not p.hostname or p.username or p.password or p.port:
        raise ValueError("Expected an HTTPS publisher URL")
    pairs = [(k,v) for k,v in parse_qsl(p.query, keep_blank_values=True) if not k.lower().startswith("utm_") and k.lower() not in {"fbclid","gclid","ref"}]
    return urlunsplit(("https", p.hostname.lower(), p.path.rstrip("/") or "/", urlencode(sorted(pairs)), ""))

class Publisher:
    def __init__(self, host):
        self.host = host.removeprefix("www.")
        self.session = requests.Session()
        self.session.headers["User-Agent"] = AGENT + "/1.0"
        self.rules = {}
        self.last = {}

    def owns(self, url):
        return urlsplit(canonical(url)).hostname in {self.host, "www." + self.host}

    def request(self, url, limit, delay=1):
        host = urlsplit(url).hostname
        for attempt in range(3):
            time.sleep(max(0, self.last.get(host, 0) + delay - time.monotonic()))
            self.last[host] = time.monotonic()
            try:
                with self.session.get(url, timeout=(6, 12), allow_redirects=False, stream=True) as response:
                    if response.status_code == 429:
                        retry = response.headers.get("Retry-After", "")
                        if not retry.isdigit() or int(retry) > 20:
                            raise ValueError("Publisher rate limited the request. Waiting for the next scheduled run.")
                        time.sleep(int(retry))
                        raise requests.RequestException("Publisher rate limit")
                    if response.status_code == 404 and urlsplit(url).path == "/robots.txt":
                        return b"", None
                    if response.is_redirect:
                        return None, urljoin(url, response.headers["Location"])
                    response.raise_for_status()
                    data = bytearray()
                    for chunk in response.iter_content(65536):
                        data.extend(chunk)
                        if len(data) > limit:
                            raise ValueError("Publisher response exceeded the size limit")
                    return bytes(data), None
            except requests.RequestException as error:
                if (getattr(error.response, "status_code", 500) < 500) or attempt == 2:
                    raise
                time.sleep(2 ** attempt)

    def robots(self, url):
        host = urlsplit(url).hostname
        if host not in self.rules:
            content, redirect = self.request(f"https://{host}/robots.txt", 512_000)
            if redirect:
                if not self.owns(redirect) or urlsplit(redirect).path != "/robots.txt":
                    raise ValueError("Unsupported robots.txt redirect")
                content, redirect = self.request(redirect, 512_000)
                if redirect:
                    raise ValueError("Repeated robots.txt redirect")
            if content.lstrip().startswith(b"<"):
                raise ValueError("Publisher did not return robots.txt")
            self.rules[host] = Protego.parse(content.decode("utf-8", "replace"))
        return self.rules[host]

    def get(self, url, limit=5_000_000):
        for _ in range(4):
            if not self.owns(url):
                raise ValueError("Publisher redirected outside its configured domain")
            rules = self.robots(url)
            if not rules.can_fetch(url, AGENT):
                raise ValueError("Publisher robots.txt disallows this path")
            data, redirect = self.request(url, limit, max(1, rules.crawl_delay(AGENT) or 0))
            if not redirect:
                return data
            url = redirect
        raise ValueError("Too many publisher redirects")

def news_xml(data, client, id_for, *, check_freshness=True):
    root = fromstring(data)
    if root.tag.split("}")[-1] != "urlset":
        raise ValueError("Expected a news sitemap")
    articles = []
    for node in root:
        url = node.findtext(SM + "loc")
        news = node.find(NEWS + "news")
        if news is None or not url or not client.owns(url):
            continue
        title = clean(news.findtext(NEWS + "title"), 1000)
        if not title:
            continue
        url = canonical(url)
        articles.append(dict(url=url, external_id=id_for(url), headline=title, description=None,
            publication_day=None,
            image_url=node.findtext(f"{IMAGE}image/{IMAGE}loc"),
            language=clean(news.findtext(f"{NEWS}publication/{NEWS}language"), 12),
            category=category(url, (news.findtext(NEWS + "keywords") or "").split(",")[0].strip()),
            published_at=stamp(news.findtext(NEWS + "publication_date")),
            source_updated_at=stamp(node.findtext(SM + "lastmod"))))
    if not articles:
        raise ValueError("No parseable news metadata in the sitemap")
    dates = [datetime.fromisoformat(a["published_at"]).timestamp() for a in articles if a["published_at"]]
    if check_freshness and dates and max(dates) < datetime.now(timezone.utc).timestamp()-3*86400:
        raise ValueError("The publisher news sitemap has no recent publication timestamps")
    return articles

def trailing_id(url):
    match = re.search(r"(?:-|/)(\d{4,})(?:/|$)", urlsplit(url).path)
    return match.group(1) if match else None

def article_meta(data, url, client, id_for, modified, dates=None):
    soup = BeautifulSoup(data, "html.parser")
    def meta(*keys):
        for key in keys:
            item = soup.find("meta", attrs={"property": key}) or soup.find("meta", attrs={"name": key})
            if item and item.get("content"):
                return item["content"]
        return None
    link = soup.find("link", rel="canonical")
    candidate = urljoin(url, link.get("href") or url) if link else url
    url = canonical(candidate) if client.owns(candidate) else canonical(url)
    structured = {}
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            value = json.loads(script.string or "")
        except ValueError:
            continue
        candidates = value.get("@graph", [value]) if isinstance(value, dict) else value
        if isinstance(candidates, list):
            structured = next((block for block in candidates if isinstance(block, dict) and
                any(t in {"NewsArticle", "Article", "ReportageNewsArticle"} for t in
                    (block.get("@type") if isinstance(block.get("@type"), list) else [block.get("@type")]))), {})
        if structured:
            break
    exact, day, edited = dates(soup) if dates else (None, None, None)
    title = clean(meta("og:title", "twitter:title") or structured.get("headline"), 1000)
    if not title:
        raise ValueError("Article metadata lacks a headline")
    return dict(url=url, external_id=id_for(url), headline=title,
        description=clean(meta("og:description", "description") or structured.get("description"), 320),
        image_url=meta("og:image", "twitter:image"),
        language=clean((soup.html.get("lang") or "").split("-")[0], 12) if soup.html else None,
        category=category(url, meta("article:section") or ""),
        published_at=stamp(meta("article:published_time", "datePublished", "dcterms.date") or structured.get("datePublished")) or exact,
        publication_day=day,
        source_updated_at=stamp(meta("article:modified_time") or structured.get("dateModified")) or edited or modified)

def sitemap_articles(client, home, known, maximum, id_for, dates=None):
    index = fromstring(client.get(home + "/sitemap.xml"))
    partitions = sorted(((stamp(node.findtext(SM + "lastmod")) or "", node.findtext(SM + "loc"))
        for node in index if node.findtext(SM + "loc")), reverse=True)
    if not partitions:
        raise ValueError("Sitemap index contained no partitions")
    newest = fromstring(client.get(partitions[0][1], 12_000_000))
    entries = sorted(((stamp(node.findtext(SM + "lastmod")) or "", canonical(node.findtext(SM + "loc")))
        for node in newest if node.findtext(SM + "loc") and client.owns(node.findtext(SM + "loc"))), reverse=True)
    if not entries:
        raise ValueError("Latest sitemap partition is empty")
    if entries[0][0] and datetime.fromisoformat(entries[0][0]).timestamp() < datetime.now(timezone.utc).timestamp()-3*86400:
        raise ValueError("The latest sitemap partition has not changed in three days")
    cutoff = datetime.now(timezone.utc).timestamp() - 86400 * 2
    pending = [(modified, url) for modified, url in entries
        if modified and datetime.fromisoformat(modified).timestamp() >= cutoff
        and modified != stamp(known.get(url))]
    results, errors = [], []
    for modified, url in pending[:maximum]:
        try:
            article = article_meta(client.get(url, 2_000_000), url, client, id_for, modified, dates)
            article["discovery_url"] = url
            article["discovery_version"] = modified
            results.append(article)
        except (ValueError, requests.RequestException) as error:
            errors.append(str(error)[:240])
            if "rate limit" in str(error).lower() or getattr(getattr(error, "response", None), "status_code", None) in {403, 429}:
                break
    return results, errors
