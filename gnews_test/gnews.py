"""Google News search RSS: build dated queries, fetch, parse.

Feed URL: https://news.google.com/rss/search?q=<query after:YYYY-MM-DD before:YYYY-MM-DD>&hl=..&gl=IN&ceid=IN:..
A search feed returns at most ~100 items, so keep windows short (1-3 days).
"""
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

EDITIONS = {
    "en": {"hl": "en-IN", "gl": "IN", "ceid": "IN:en"},
    "te": {"hl": "te", "gl": "IN", "ceid": "IN:te"},
}
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def feed_url(query, after, before, lang="en"):
    q = f"{query} after:{after} before:{before}"
    params = {"q": q, **EDITIONS[lang]}
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode(params)


def http_get(url, timeout=30, retries=3, pause=2.0):
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(pause * (i + 1))
    raise last


def parse_feed(xml_bytes):
    root = ET.fromstring(xml_bytes)
    items = []
    for it in root.iter("item"):
        src = it.find("source")
        pub = it.findtext("pubDate")
        try:
            pub_iso = parsedate_to_datetime(pub).isoformat() if pub else None
        except (TypeError, ValueError):
            pub_iso = None
        items.append({
            "title": (it.findtext("title") or "").strip(),
            "gnews_link": (it.findtext("link") or "").strip(),
            "guid": (it.findtext("guid") or "").strip(),
            "published": pub_iso,
            "source_name": src.text.strip() if src is not None and src.text else None,
            "source_url": src.get("url") if src is not None else None,
        })
    return items
