"""Builds andhrajyothy_sitemaps.ipynb. Run: python3 build_andhrajyothy_nb.py
Simple collector: daily sitemap -> every story page -> one CSV per day on Drive. Analysis comes later."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
cells = []
def md(s): cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})
def code(s): cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})

md(r"""
# Andhra Jyothy stories, day by day from the newest day backwards

For each day it reads the site's daily sitemap
(`https://www.andhrajyothy.com/sitemaps/post-sitemap-2026/post-sitemap-2026-12-19.xml`), opens every story on it,
and adds every story to one file per year on Drive: `MyDrive/political-intell/andhrajyothy/andhrajyothy_2026.csv`,
`andhrajyothy_2025.csv` ... Finished days are listed in `days_done.csv`, and `progress.txt` shows the last day
finished, so you can see how far it got. If it stops midway, Run all again: it carries on from where it stopped,
and a day that was cut off halfway is not saved twice.

Columns: id (number at the end of the address), day, url, section, district (from the address), lastmod, published, title, summary, dateline
(place or "ఇంటర్నెట్ డెస్క్"), source line, body (full text, "ఇవీ చదవండి" and what follows cut off), image, image caption.

**Run:** Runtime > Run all. It starts at the day before yesterday and goes back one day at a time to 2020-01-01,
working on 4 days at once and reading 8 story pages per day at once. Finished days are skipped, so after a disconnect just Run all
again. `ONLY_ONE_DAY = True` does a single day.
""")

code(r"""
!pip -q install trafilatura
""")

code(r"""
# ---------- Settings ----------
ONLY_ONE_DAY = False       # True: one day only. False: walk back day by day to STOP_AT.
START_DAY = None           # None = the day before yesterday (India time); or e.g. "2024-02-23"
STOP_AT = "2020-01-01"     # oldest day to collect
DAY_WORKERS = 4            # days worked on at the same time
WORKERS = 8                # story pages read at the same time within each day (4 x 8 = 32 pages at once)
PAUSE = 0.3                # seconds each worker waits between pages
DRIVE_DIR = "/content/drive/MyDrive/political-intell"
""")

code(r"""
# ---------- Setup and helpers ----------
import os, re, csv, time, random, html, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
import threading
SAVE_LOCK = threading.Lock()    # one day at a time writes to the Drive files
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
import trafilatura
try:
    from google.colab import drive
    drive.mount("/content/drive")
    BASE = DRIVE_DIR
except ImportError:
    BASE = os.path.abspath("political-intell-out")
OUT = os.path.join(BASE, "andhrajyothy")
os.makedirs(OUT, exist_ok=True)
DONE = os.path.join(OUT, "days_done.csv")

def days_done():
    if not os.path.exists(DONE):
        return set()
    return {r["day"] for r in csv.DictReader(open(DONE, encoding="utf-8"))}

PROGRESS = os.path.join(OUT, "progress.txt")
_ids = {}
def ids_in(year):
    # story ids already in a year's file, so a day cut off halfway is not saved twice
    if year not in _ids:
        p = os.path.join(OUT, f"andhrajyothy_{year}.csv")
        _ids[year] = {r["id"] for r in csv.DictReader(open(p, encoding="utf-8"))} if os.path.exists(p) else set()
    return _ids[year]

def write_progress():
    done_now = days_done()
    # days finish out of order when several run at once, so also show the unbroken run back from the start
    d, gap_free = START, None
    while d in done_now:
        gap_free = d
        d = (date.fromisoformat(d) - timedelta(days=1)).isoformat()
    with open(PROGRESS, "w", encoding="utf-8") as f:
        f.write(f"updated: {datetime.now(IST):%Y-%m-%d %H:%M} India time\n"
                f"every day done from {START} back to: {gap_free or 'none yet'}\n"
                f"days finished: {len(done_now)}\noldest day finished: {min(done_now)}\n")

def append_csv(path, rows, fields):
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerows(rows)
SITE = "https://www.andhrajyothy.com"
IST = timezone(timedelta(hours=5, minutes=30))
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9", "image": "http://www.google.com/schemas/sitemap-image/1.1"}
COLUMNS = ["day", "id", "url", "section", "district", "lastmod", "published", "title", "summary", "dateline",
           "source_line", "body", "body_chars", "image", "image_caption"]

def fetch(url, tries=4):
    # page bytes, or None when the page does not exist (404)
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "te,en;q=0.8"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return None
            if i == tries - 1:
                raise
            time.sleep(20 * (i + 1))
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(10 * (i + 1))

def day_url(d):
    return f"{SITE}/sitemaps/post-sitemap-{d[:4]}/post-sitemap-{d}.xml"

def newest_day():
    # the year file lists every daily file; today's file appears only after the day ends
    for y in (datetime.now(IST).year, datetime.now(IST).year - 1):
        body = fetch(f"{SITE}/sitemaps/post-sitemap-{y}.xml")
        days = sorted(re.findall(r"post-sitemap-(\d{4}-\d{2}-\d{2})\.xml", (body or b"").decode("utf-8", "replace")))
        if days:
            return days[-1]
    return (datetime.now(IST).date() - timedelta(days=2)).isoformat()

def sitemap_rows(d):
    body = fetch(day_url(d))
    if body is None:
        return None
    rows = []
    for u in ET.fromstring(body).findall("sm:url", NS):
        img = u.find("image:image", NS)
        rows.append({"url": (u.findtext("sm:loc", "", NS) or "").strip(),
                     "lastmod": (u.findtext("sm:lastmod", "", NS) or "").strip(),
                     "image": (img.findtext("image:loc", "", NS) or "").strip() if img is not None else "",
                     "image_caption": (img.findtext("image:title", "", NS) or "").strip() if img is not None else ""})
    return rows

def from_address(url):
    # /2024/telangana/nalgonda/<title>-1215311.html -> section telangana, district nalgonda, id 1215311
    parts = [p for p in re.sub(r"^https?://[^/]+", "", url).split("/") if p]
    if parts and re.fullmatch(r"\d{4}", parts[0]):
        parts = parts[1:]
    folders = parts[:-1]
    m = re.search(r"-(\d+)\.html$", url)
    return {"id": m.group(1) if m else "", "section": folders[0] if folders else "",
            "district": "/".join(folders[1:])}

def meta(h, name):
    m = (re.search(r'<meta[^>]+(?:property|name)=["\']' + re.escape(name) + r'["\'][^>]*content=["\']([^"\']*)', h, re.I) or
         re.search(r'<meta[^>]+content=["\']([^"\']*)["\'][^>]*(?:property|name)=["\']' + re.escape(name) + r'["\']', h, re.I))
    return html.unescape(m.group(1)).strip() if m else ""

READ_MORE = re.compile(r"^(ఇవీ చదవండి|ఇవి కూడా చదవండి|ఇది కూడా చదవండి|మరిన్ని వార్తలు|Also Read)")

def read_story(url):
    body = fetch(url)
    if body is None:
        return {}
    h = body.decode("utf-8", "replace")
    title, summary = meta(h, "og:title"), meta(h, "og:description")
    text = trafilatura.extract(h, include_comments=False, include_tables=False) or ""
    # page text: headline / "ABN , Publish Date - ..." / summary / "place: body..." / "ఇవీ చదవండి:" related links
    lines, source_line = [], ""
    for l in (x.strip() for x in text.split("\n")):
        if not l or l == title or l == summary:
            continue
        if READ_MORE.match(l):
            break
        if not source_line and "Publish Date" in l and len(l) < 150:
            source_line = l; continue
        lines.append(l)
    m = re.match(r"^\s*([^:]{2,40}?)\s*:\s", lines[0]) if lines else None
    dateline = re.split(r"[,(]", m.group(1))[0].strip() if m and len(m.group(1).split()) <= 6 else ""
    text = "\n".join(lines)
    return {"published": meta(h, "article:published_time"), "title": title, "summary": summary,
            "dateline": dateline, "source_line": source_line, "body": text, "body_chars": len(text),
            "image": meta(h, "og:image")}

def collect_day(d):
    rows = sitemap_rows(d)
    if rows is None:
        print(f"{d}: no sitemap file")
        return None
    def one(r):
        try:
            s = read_story(r["url"])
        except Exception as e:
            print("   could not read", r["url"], e); s = {}
        time.sleep(PAUSE + random.random() * PAUSE)
        return {"day": d, "url": r["url"], "lastmod": r["lastmod"], **from_address(r["url"]), **s,
                "image": s.get("image") or r["image"], "image_caption": r["image_caption"]}
    t0 = time.time()
    with ThreadPoolExecutor(WORKERS) as ex:
        out = list(ex.map(one, rows))
    with SAVE_LOCK:
        have = ids_in(d[:4])
        out = [r for r in out if r.get("id") and r["id"] not in have]
        append_csv(os.path.join(OUT, f"andhrajyothy_{d[:4]}.csv"), out, COLUMNS)
        have.update(r["id"] for r in out)
        empty = sum(1 for r in out if not r.get("body_chars"))
        append_csv(DONE, [{"day": d, "stories": len(out), "without_text": empty}], ["day", "stories", "without_text"])
        write_progress()
    print(f"{d}: {len(out)} stories saved ({empty} without text) in {time.time() - t0:.0f}s")
    return out
""")

code(r"""
# ---------- Collect ----------
START = START_DAY or (datetime.now(IST).date() - timedelta(days=2)).isoformat()
done = days_done()
todo, d = [], START
while d >= STOP_AT:
    if d not in done or ONLY_ONE_DAY:
        todo.append(d)
    if ONLY_ONE_DAY:
        break
    d = (date.fromisoformat(d) - timedelta(days=1)).isoformat()
print(f"starting at {START} | {len(done)} days already saved | {len(todo)} days to do, {DAY_WORKERS} at a time")
missing = 0
for k in range(0, len(todo), DAY_WORKERS):
    batch = todo[k:k + DAY_WORKERS]                      # newest first
    with ThreadPoolExecutor(DAY_WORKERS) as ex:
        results = list(ex.map(collect_day, batch))
    for got in results:
        missing = missing + 1 if got is None else 0
    if missing >= 60:
        print("60 days in a row without a sitemap: the archive seems to end here."); break
""")

code(r"""
# ---------- Check: newest days saved ----------
import pandas as pd
print(pd.read_csv(DONE).sort_values("day", ascending=False).head(15).to_string(index=False))
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "name": "python3"},
      "language_info": {"name": "python"}, "colab": {"provenance": []}}, "nbformat": 4, "nbformat_minor": 0}
json.dump(nb, open(os.path.join(HERE, "andhrajyothy_sitemaps.ipynb"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote andhrajyothy_sitemaps.ipynb with", len(cells), "cells")
