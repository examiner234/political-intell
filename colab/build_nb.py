"""Builds kcr_google_news.ipynb from the cells below. Run: python3 build_nb.py"""
import json

cells = []
def md(s): cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})
def code(s): cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})

md(r"""
# KCR news collector: Google News, 2014 to today (English + Telugu)

Collects every Google News item it can find for one leader, decodes the links to the real article
addresses, and saves them to your Google Drive. It only **collects**; building the timeline comes later.

**How to run**
1. Runtime > Run all. Allow Google Drive access when asked.
2. Edit the aliases in the *Settings* cell if you want more spellings, then run again.
3. It is **resumable**: if Colab disconnects or Google slows you down, just run all again. Finished date ranges and decoded links are skipped.

**Where results land** (in your Drive): `MyDrive/political-intell/kcr/`
- `kcr_news.csv` and `kcr_news.jsonl`: one row per article, with IST date, title, source, decoded URL, edition(s) and alias(es) matched.
- `slices.jsonl`, `items.jsonl`, `decoded.jsonl`: progress logs that make resuming work. Don't delete them mid-run.

**How it slices dates.** A Google News search feed returns at most about 100 items. The notebook starts with
14-day windows before 2019 and 7-day windows from 2019 (2019 onward is much denser), and splits any window
that comes back near the cap in half, down to one day. Each alias is searched separately, which in testing
found more articles than one combined OR search, and long OR searches made Google ignore the dates. Expect a full run to take several hours (roughly 7 to 9) because of the polite pauses.
""")

code(r"""
!pip -q install googlenewsdecoder
""")

code(r"""
# ---------- Settings (edit these) ----------
PERSON = "kcr"

# Each alias is searched on its own, as an exact phrase, so every row records which alias found it.
# Long OR-queries are avoided on purpose: in testing, a 7-term OR query made Google ignore the dates.
# A phrase also matches longer names that contain it ("Chandrashekar Rao" finds "K Chandrashekar Rao").
# Add more spellings freely; each one adds roughly an hour to a full 2014-to-today run.
ALIASES_EN = [
    "KCR",
    "Chandrashekar Rao",
    "Chandrasekhar Rao",
    "Chandrashekhar Rao",
    "Kalvakuntla",          # his family name: also finds KTR (Kalvakuntla Taraka Rama Rao) and Kavitha
]
ALIASES_TE = [
    "కేసీఆర్",
    "కేసిఆర్",
    "చంద్రశేఖర్ రావు",
    "చంద్రశేఖర్‌రావు",
    "KCR",                  # Telugu sites also print it in English
]
# Aliases that can mean other people. Rows found ONLY through these get broad_only = yes, so you can
# review them (people.tsv also has A. Chandrasekhar Rao, Zahirabad, and Simhadri Chandrasekhar Rao, Machilipatnam).
BROAD = {"Chandrasekhar Rao", "Chandrashekhar Rao", "Kalvakuntla", "చంద్రశేఖర్ రావు", "చంద్రశేఖర్‌రావు"}

START = "2014-01-01"
END = None                 # None = today

EDITIONS = {
    "en": {"hl": "en-IN", "gl": "IN", "ceid": "IN:en", "aliases": ALIASES_EN},
    "te": {"hl": "te",    "gl": "IN", "ceid": "IN:te", "aliases": ALIASES_TE},
}

FIRST_SLICE_DAYS = {2014: 14, 2015: 14, 2016: 14, 2017: 14, 2018: 14}   # other years: 7
DEFAULT_SLICE_DAYS = 7
SPLIT_AT = 90              # split a window when it returns this many items or more
FEED_PAUSE = 2.0           # seconds between feed requests (plus up to 1s random jitter)
DECODE_INTERVAL = 2.0      # seconds between decoder calls; 1s caused failures in our test
MAX_CONSECUTIVE_ERRORS = 8 # stop and ask you to rerun later if Google keeps refusing

DRIVE_DIR = "/content/drive/MyDrive/political-intell"
""")

code(r"""
# ---------- Storage: Google Drive in Colab, a local folder elsewhere ----------
import os
try:
    from google.colab import drive
    drive.mount("/content/drive")
    BASE = DRIVE_DIR
except ImportError:
    BASE = os.path.abspath("political-intell-out")
OUT = os.path.join(BASE, PERSON)
os.makedirs(OUT, exist_ok=True)
print("Saving to", OUT)
""")

code(r"""
# ---------- Helpers ----------
import json, random, re, time, urllib.parse, urllib.request, urllib.error
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
IST = timezone(timedelta(hours=5, minutes=30))
P = lambda name: os.path.join(OUT, name)

def load_jsonl(path):
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass   # a half-written last line after a disconnect
    return out

def append_jsonl(path, rows):
    with open(path, "a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

def or_query(terms):
    return " OR ".join(f'"{t}"' for t in terms)

def feed_url(query, after, before, ed):
    e = EDITIONS[ed]
    params = {"q": f"{query} after:{after} before:{before}", "hl": e["hl"], "gl": e["gl"], "ceid": e["ceid"]}
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode(params)

class Refused(Exception):
    pass

def fetch(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and i < tries - 1:
                wait = 60 * (i + 1)
                print(f"  Google answered {e.code}; waiting {wait}s")
                time.sleep(wait)
                continue
            raise Refused(f"HTTP {e.code}")
        except Exception as e:
            if i == tries - 1:
                raise Refused(repr(e)[:200])
            time.sleep(10 * (i + 1))

def parse_feed(xml_bytes):
    items = []
    for it in ET.fromstring(xml_bytes).iter("item"):
        src = it.find("source")
        pub = it.findtext("pubDate")
        try:
            pub_dt = parsedate_to_datetime(pub)
        except (TypeError, ValueError):
            pub_dt = None
        source = src.text.strip() if src is not None and src.text else ""
        title = (it.findtext("title") or "").strip()
        if source and title.endswith(" - " + source):
            title = title[: -len(" - " + source)]
        items.append({
            "guid": (it.findtext("guid") or "").strip(),
            "gnews_link": (it.findtext("link") or "").strip(),
            "title": title,
            "source": source,
            "source_site": src.get("url", "") if src is not None else "",
            "published_utc": pub_dt.astimezone(timezone.utc).isoformat() if pub_dt else None,
            "date_ist": pub_dt.astimezone(IST).date().isoformat() if pub_dt else None,
        })
    return items

def norm(s):
    return re.sub(r"[\u200c\u200d]", "", s).lower()

def aliases_in(title):
    t = norm(title)
    return [a for a in dict.fromkeys(ALIASES_EN + ALIASES_TE) if norm(a) in t]
""")

code(r"""
# ---------- Step 1: collect feed items, alias by alias, window by window ----------
end = date.fromisoformat(END) if END else date.today()
start = date.fromisoformat(START)

done = {}   # (edition, alias, after, before) -> status
for r in load_jsonl(P("slices.jsonl")):
    done[(r["edition"], r["alias"], r["after"], r["before"])] = r["status"]

errors = 0
stats = {"requests": 0, "items": 0, "outside_dates": 0}

def run_slice(ed, alias, a, b):
    global errors
    key = (ed, alias, a.isoformat(), b.isoformat())
    status = done.get(key)
    if status == "ok":
        return
    if status == "split":
        return split(ed, alias, a, b)
    try:
        items = parse_feed(fetch(feed_url(f'"{alias}"', a.isoformat(), b.isoformat(), ed)))
        errors = 0
    except Refused as e:
        errors += 1
        print(f"  {ed} {alias} {a}..{b} failed: {e}")
        if errors >= MAX_CONSECUTIVE_ERRORS:
            raise SystemExit("Google keeps refusing. Progress is saved; run all again in an hour.")
        return
    finally:
        stats["requests"] += 1
        time.sleep(FEED_PAUSE + random.random())
    # Keep only items dated inside the window (one day of slack for time zones).
    lo, hi = (a - timedelta(days=1)).isoformat(), (b + timedelta(days=1)).isoformat()
    kept = [it for it in items if it["published_utc"] and lo <= it["published_utc"][:10] <= hi]
    outside = len(items) - len(kept)
    stats["outside_dates"] += outside
    if items and outside > len(items) / 2:
        print(f"  warning: {ed} {alias} {a}..{b}: {outside} of {len(items)} items were outside the dates")
    n = len(items)
    status = "split" if n >= SPLIT_AT and (b - a).days > 1 else "ok"
    for it in kept:
        it.update(edition=ed, alias=alias, slice_after=a.isoformat(), slice_before=b.isoformat())
    append_jsonl(P("items.jsonl"), kept)   # keep items even from windows we then split
    append_jsonl(P("slices.jsonl"), [{"edition": ed, "alias": alias, "after": a.isoformat(),
                                      "before": b.isoformat(), "n": n, "kept": len(kept), "status": status}])
    done[key] = status
    stats["items"] += len(kept)
    if status == "split":
        split(ed, alias, a, b)

def split(ed, alias, a, b):
    mid = a + timedelta(days=(b - a).days // 2)
    run_slice(ed, alias, a, mid)
    run_slice(ed, alias, mid, b)

for ed, cfg in EDITIONS.items():
    for alias in cfg["aliases"]:
        d = start
        while d <= end:
            step = FIRST_SLICE_DAYS.get(d.year, DEFAULT_SLICE_DAYS)
            nxt = min(d + timedelta(days=step), end + timedelta(days=1))
            run_slice(ed, alias, d, nxt)
            if nxt.year != d.year or nxt > end:
                print(f"{ed} {alias!r} up to {nxt}: {stats['requests']} requests this run, {stats['items']} items")
            d = nxt
print("Collection finished:", stats)
""")

code(r"""
# ---------- Step 2: merge and dedupe items ----------
raw = load_jsonl(P("items.jsonl"))
by_guid = {}
for it in raw:
    g = it["guid"] or it["gnews_link"]
    if not g:
        continue
    row = by_guid.setdefault(g, {**{k: it[k] for k in ("guid", "gnews_link", "title", "source", "source_site",
                                                         "published_utc", "date_ist")},
                                 "editions": set(), "queries": set()})
    row["editions"].add(it["edition"])
    row["queries"].add(f'{it["edition"]}:{it["alias"]}')
print(f"{len(raw)} feed items -> {len(by_guid)} unique Google News items")
""")

code(r"""
# ---------- Step 3: decode Google News links to real article addresses ----------
from googlenewsdecoder import gnewsdecoder

decoded = {r["guid"]: r for r in load_jsonl(P("decoded.jsonl"))}
todo = [g for g in by_guid if not (decoded.get(g) or {}).get("url")]
print(f"{len(todo)} links to decode ({len(decoded)} already tried)")

fails_in_row = 0
for i, g in enumerate(todo, 1):
    try:
        r = gnewsdecoder(by_guid[g]["gnews_link"], interval=DECODE_INTERVAL)
        ok = r.get("success", r.get("status"))
        rec = {"guid": g, "url": r.get("decoded_url") if ok else None, "error": None if ok else r.get("message")}
    except Exception as e:
        rec = {"guid": g, "url": None, "error": repr(e)[:200]}
    append_jsonl(P("decoded.jsonl"), [rec])
    decoded[g] = rec
    fails_in_row = 0 if rec["url"] else fails_in_row + 1
    if fails_in_row >= 15:
        print("15 failures in a row, probably rate limited. Waiting 10 minutes.")
        time.sleep(600)
        fails_in_row = 0
    if i % 200 == 0:
        ok_n = sum(1 for x in decoded.values() if x.get("url"))
        print(f"  {i}/{len(todo)} done, {ok_n} decoded in total")
print("Decoded:", sum(1 for x in decoded.values() if x.get("url")), "of", len(by_guid),
      "(run this cell again to retry failures)")
""")

code(r"""
# ---------- Step 4: save the article list ----------
import csv
from collections import Counter

rows, seen_urls = [], {}
for g, it in sorted(by_guid.items(), key=lambda kv: kv[1]["published_utc"] or ""):
    url = (decoded.get(g) or {}).get("url") or ""
    row = {
        "date_ist": it["date_ist"], "published_utc": it["published_utc"], "title": it["title"],
        "source": it["source"], "source_site": it["source_site"], "url": url,
        "editions": "|".join(sorted(it["editions"])), "aliases_matched": "|".join(aliases_in(it["title"])),
        "found_by": "|".join(sorted(it["queries"])),
        "broad_only": "yes" if all(q.split(":", 1)[1] in BROAD for q in it["queries"]) else "", "gnews_link": it["gnews_link"],
    }
    if url and url in seen_urls:   # same article reached through two Google links
        prev = seen_urls[url]
        prev["editions"] = "|".join(sorted(set(prev["editions"].split("|")) | set(row["editions"].split("|"))))
        continue
    if url:
        seen_urls[url] = row
    rows.append(row)

cols = list(rows[0].keys()) if rows else []
with open(P(f"{PERSON}_news.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    w.writerows(rows)
with open(P(f"{PERSON}_news.jsonl"), "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

print(f"Saved {len(rows)} articles to {P(PERSON + '_news.csv')}")
print("Not matched by title (Google matched the article body):", sum(1 for r in rows if not r["aliases_matched"]))
per_year = Counter((r["date_ist"] or "????")[:4] + " " + r["editions"] for r in rows)
for k in sorted(per_year):
    print(k, per_year[k])
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "name": "python3"},
      "language_info": {"name": "python"}, "colab": {"provenance": []}}, "nbformat": 4, "nbformat_minor": 0}
with open("kcr_google_news.ipynb", "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
print("wrote kcr_google_news.ipynb with", len(cells), "cells")
