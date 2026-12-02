import argparse
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.parse import urlsplit

import requests
from collector.adapters import tbs, star, waadaa, alo, ittefaq, additional, somoy, dbc
from collector.core import Publisher, trailing_id
from collector.feeds import authorized_feeds

ADAPTERS = dict(tbs=tbs.collect, star=star.collect, waadaa=waadaa.collect, alo=alo.collect, ittefaq=ittefaq.collect, dbc=dbc.collect, rtv=additional.rtv, tribune=additional.tribune, newage=additional.newage, channel24=additional.channel24, somoy=somoy.collect)
FEED_PUBLISHERS = {
    "tbs": ("tbsnews.net", trailing_id, "en"),
    "star": ("thedailystar.net", trailing_id, "en"),
    "waadaa": ("dailywaadaa.com", lambda url: None, "en"),
    "alo": ("prothomalo.com", lambda url: urlsplit(url).path.rsplit("/",1)[-1], "bn"),
    "ittefaq": ("ittefaq.com.bd", trailing_id, "bn"),
    "dbc": ("dbcnews.tv", trailing_id, "bn"),
    "rtv": ("rtvonline.com", trailing_id, "bn"),
    "tribune": ("dhakatribune.com", trailing_id, "en"),
    "newage": ("newagebd.net", trailing_id, "en"),
    "channel24": ("channel24bd.tv", trailing_id, "bn"),
    "somoy": ("somoynews.com.bd", trailing_id, "bn"),
}

def collect_articles(source, known, maximum):
    configured = json.loads(os.environ.get("VANTAGE_SYNDICATION_FEEDS") or "{}")
    feeds = configured.get(source)
    if feeds:
        host, identify, language = FEED_PUBLISHERS[source]
        return authorized_feeds(feeds, Publisher(host), identify, language)
    return ADAPTERS[source](known, maximum)

class Store:
    def __init__(self):
        self.url = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/"
        key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
        self.headers = {"apikey": key, "Authorization": "Bearer " + key, "Prefer": "return=minimal"}

    def call(self, method, path, data=None, params=None, output=True):
        response = requests.request(method, self.url + path, headers=self.headers, json=data, params=params, timeout=(8,30))
        if not response.ok:
            raise RuntimeError(f"Database request failed ({response.status_code}): {path}")
        return response.json() if output and response.content else None

    def rpc(self, name, data=None):
        return self.call("POST", "rpc/" + name, data or {})

def public_error(message):
    message = re.sub(r"https?://\S+", "[URL]", message)
    message = re.sub(r"(?i)(bearer\s+|apikey[=:]\s*)[^\s,]+", r"\1[redacted]", message)
    return message[:240]

def collect(source, store=None, maximum=16):
    attempted = datetime.now(timezone.utc).isoformat()
    count, errors, succeeded = 0, [], False
    try:
        known = {}
        if store and source in {"tbs","star","ittefaq","rtv","newage","dbc"}:
            offset = 0
            while True:
                entries = store.call("GET", "discovery_cache", params={"source_id":"eq."+source,"select":"url,version","order":"url","limit":500,"offset":offset})
                known.update({item["url"]:item["version"] for item in entries})
                if len(entries) < 500:
                    break
                offset += 500
        articles, errors = collect_articles(source, known, maximum)
        for item in articles:
            if source != "tbs":
                item["description"] = None
                item["image_url"] = None
            if item["image_url"] and urlsplit(item["image_url"]).scheme != "https":
                item["image_url"] = None
        if store:
            for i in range(0,len(articles),150):
                count += store.rpc("ingest", {"source_key":source,"batch":articles[i:i+150]})
        else:
            count = len(articles)
            print(f"{source}: {count} parsed; sample dates: {[item['published_at'] for item in articles[:3]]}")
        succeeded = bool(articles) or not errors
    except Exception as error:
        response = getattr(error, "response", None)
        if isinstance(error, requests.HTTPError) and response is not None:
            resource = urlsplit(response.url or "").path
            stage = "robots.txt" if resource == "/robots.txt" else ("RSS feed" if "feed" in resource or "rss" in resource else "publisher content")
            errors.append(f"Publisher returned HTTP {response.status_code} for {stage}")
        else:
            errors.append(f"{type(error).__name__}: {error}"[:400])
    problem = " | ".join(dict.fromkeys(public_error(error) for error in errors))[:600] or None
    if problem:
        print(f"{source}: {problem}", file=sys.stderr)
    if store:
        health = {"last_attempt":attempted,"error":problem}
        if succeeded:
            health["last_success"] = datetime.now(timezone.utc).isoformat()
        store.call("PATCH","news_sources",health,{"id":"eq."+source},False)
        store.call("POST","scraper_logs",{"source_id":source,"items":count,"error":problem},output=False)
    return succeeded

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe",action="store_true",help="Validate live publishers without any database writes")
    parser.add_argument("--source",choices=ADAPTERS)
    parser.add_argument("--force",action="store_true")
    args = parser.parse_args()
    store = None if args.probe else Store()
    token = store.rpc("claim_collection",{"force_run":args.force}) if store else None
    if store and not token:
        print("Collection is already running or waiting for its next interval.")
        return
    try:
        enabled = set(ADAPTERS)
        if store:
            enabled = {row["id"] for row in store.call("GET","news_sources",params={"enabled":"eq.true","select":"id"})}
        sources = [key for key in ADAPTERS if key in enabled and (not args.source or key==args.source)]
        failures = []
        with ThreadPoolExecutor(max_workers=5) as pool:
            jobs = {key:pool.submit(collect,key,store,3 if args.probe else 16) for key in sources}
            for source,future in jobs.items():
                try:
                    if not future.result():
                        failures.append(source)
                except Exception as error:
                    print(f"{source}: {error}",file=sys.stderr)
                    failures.append(source)
        if store:
            store.rpc("prune")
        if failures:
            raise SystemExit("Collection failed for " + ", ".join(failures))
    finally:
        if store:
            store.rpc("finish_collection",{"token":token})

if __name__ == "__main__":
    main()
