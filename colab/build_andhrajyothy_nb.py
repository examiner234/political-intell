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
and saves that day as its own file on Drive: `MyDrive/political-intell/andhrajyothy/days/2026/2026-12-19.csv`.
A day file is written only when the whole day is read, so a day that failed or was cut off is simply done again
on the next run. At the end the day files are joined into one file per year: `andhrajyothy_2026.csv`, ...
`progress.txt` shows how far it got.

Columns: id (number at the end of the address), day, url, section, district (from the address), lastmod, published,
title, summary, dateline (place or "ఇంటర్నెట్ డెస్క్"), source line, body ("ఇవీ చదవండి" and what follows cut off),
image, image caption.

**Run:** Runtime > Run all. It starts at the day before yesterday and goes back to 2020-01-01, 4 days at once and
8 story pages per day at once. After a disconnect just Run all again. Please run only one copy of the notebook at a
time, because two copies writing the same Drive folder can spoil files.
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
SAVE_LOCK = threading.Lock()    # one day at a time updates progress.txt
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
DAYS = os.path.join(OUT, "days")
os.makedirs(DAYS, exist_ok=True)
PROGRESS = os.path.join(OUT, "progress.txt")
csv.field_size_limit(10**8)

def day_file(d):
    return os.path.join(DAYS, d[:4], f"{d}.csv")

def days_done():
    # a day is done when its own file exists
    return {f[:-4] for y in os.listdir(DAYS) if os.path.isdir(os.path.join(DAYS, y))
            for f in os.listdir(os.path.join(DAYS, y)) if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.csv", f)}

def write_csv(path, rows, fields):
    # write to a temporary name first, then rename, so a file is never left half written
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
    os.replace(path + ".tmp", path)

def write_progress():
    done_now = days_done()
    d, gap_free = START, None
    while d in done_now:
        gap_free = d
        d = (date.fromisoformat(d) - timedelta(days=1)).isoformat()
    with open(PROGRESS, "w", encoding="utf-8") as f:
        f.write(f"updated: {datetime.now(IST):%Y-%m-%d %H:%M} India time\n"
                f"every day done from {START} back to: {gap_free or 'none yet'}\n"
                f"days finished: {len(done_now)}\noldest day finished: {min(done_now) if done_now else '-'}\n")
SITE = "https://www.andhrajyothy.com"
IST = timezone(timedelta(hours=5, minutes=30))
START = START_DAY or (datetime.now(IST).date() - timedelta(days=2)).isoformat()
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
    # returns the number of stories saved, None when the site has no file for that day, "error" when it failed
    try:
        rows = sitemap_rows(d)
    except Exception as e:
        print(f"{d}: could not read the sitemap ({str(e)[:120]}); will try again next run")
        return "error"
    if rows is None:
        print(f"{d}: no sitemap file")
        return None
    def one(r):
        try:
            s = read_story(r["url"])
        except Exception as e:
            print("   could not read", r["url"], str(e)[:100]); s = {}
        time.sleep(PAUSE + random.random() * PAUSE)
        return {"day": d, "url": r["url"], "lastmod": r["lastmod"], **from_address(r["url"]), **s,
                "image": s.get("image") or r["image"], "image_caption": r["image_caption"]}
    t0 = time.time()
    try:
        with ThreadPoolExecutor(WORKERS) as ex:
            out = list(ex.map(one, rows))
        seen, keep = set(), []
        for r in out:
            if r.get("id") and r["id"] not in seen:
                seen.add(r["id"]); keep.append(r)
        if rows and not keep:
            print(f"{d}: sitemap had {len(rows)} links but no story could be read; will try again next run")
            return "error"
        write_csv(day_file(d), keep, COLUMNS)
        with SAVE_LOCK:
            write_progress()
    except Exception as e:
        print(f"{d}: failed ({str(e)[:150]}); will try again next run")
        return "error"
    empty = sum(1 for r in keep if not r.get("body_chars"))
    print(f"{d}: {len(keep)} stories saved ({empty} without text) in {time.time() - t0:.0f}s")
    return len(keep)
""")

code(r"""
# ---------- One time: move stories saved by the earlier version into day files ----------
# The earlier version added every day to one file per year. Those files can have damaged bytes, so they are read
# carefully, and a day is kept only if it has at least as many good stories as the earlier run recorded for it.
# Other days are simply collected again. The old files are moved to andhrajyothy/old/, nothing is deleted.
OLD_DIR = os.path.join(OUT, "old")
old_year_files = sorted(f for f in os.listdir(OUT) if re.fullmatch(r"andhrajyothy_\d{4}\.csv", f)
                        and not os.path.exists(os.path.join(OUT, "migrated.txt")))
if old_year_files:
    recorded = {}
    if os.path.exists(os.path.join(OUT, "days_done.csv")):
        with open(os.path.join(OUT, "days_done.csv"), encoding="utf-8", errors="replace", newline="") as f:
            for r in csv.DictReader(f):
                try:
                    recorded[r["day"]] = max(recorded.get(r["day"], 0), int(r["stories"]))
                except (KeyError, TypeError, ValueError):
                    pass
    kept_days, dropped_days = 0, 0
    def finish(d, rows, written):
        # keep the day only if it has at least as many good stories as the earlier run recorded
        global kept_days, dropped_days
        if d in written:                      # the same day in two places of the file: collect it again
            if os.path.exists(day_file(d)): os.remove(day_file(d))
            kept_days -= 1; dropped_days += 1; return
        written.add(d)
        if recorded.get(d, 0) > 0 and len(rows) >= recorded[d] and not os.path.exists(day_file(d)):
            write_csv(day_file(d), list(rows.values()), COLUMNS); kept_days += 1
        elif not os.path.exists(day_file(d)):
            dropped_days += 1
    for fn in old_year_files:
        cur, rows, written = None, {}, set()
        with open(os.path.join(OUT, fn), encoding="utf-8", errors="replace", newline="") as f:
            for r in csv.DictReader(f):          # read row by row; each day sits in one block
                ok = (re.fullmatch(r"\d+", r.get("id") or "") and (r.get("url") or "").startswith("https://www.andhrajyothy.com/")
                      and re.fullmatch(r"\d{4}-\d{2}-\d{2}", r.get("day") or "") and "\ufffd" not in "".join(v or "" for v in r.values()))
                if not ok:
                    continue
                if r["day"] != cur:
                    if cur: finish(cur, rows, written)
                    cur, rows = r["day"], {}
                rows[r["id"]] = r
            if cur: finish(cur, rows, written)
        print(f"{fn}: {len(written)} days found")
    os.makedirs(OLD_DIR, exist_ok=True)
    for fn in old_year_files + ["days_done.csv"]:
        if os.path.exists(os.path.join(OUT, fn)):
            os.replace(os.path.join(OUT, fn), os.path.join(OLD_DIR, fn))
    with open(os.path.join(OUT, "migrated.txt"), "w") as f:
        f.write(f"{datetime.now(IST):%Y-%m-%d %H:%M}: kept {kept_days} days, {dropped_days} days to collect again\n")
    print(f"kept {kept_days} days from the earlier run; {dropped_days} days will be collected again")
else:
    print("nothing to move")
""")

code(r"""
# ---------- Collect ----------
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
        missing = missing + 1 if got is None else (0 if got != "error" else missing)
    if missing >= 60:
        print("60 days in a row without a sitemap: the archive seems to end here."); break
""")

code(r"""
# ---------- Join day files into one file per year, and show progress ----------
for y in sorted(os.listdir(DAYS)):
    files = sorted(fn for fn in os.listdir(os.path.join(DAYS, y)) if fn.endswith(".csv"))
    target, n = os.path.join(OUT, f"andhrajyothy_{y}.csv"), 0
    with open(target + ".tmp", "w", newline="", encoding="utf-8") as out_f:
        w = csv.DictWriter(out_f, fieldnames=COLUMNS, extrasaction="ignore"); w.writeheader()
        for fn in files:                         # one day at a time, so memory stays small
            with open(os.path.join(DAYS, y, fn), encoding="utf-8", newline="") as f:
                for r in csv.DictReader(f):
                    w.writerow(r); n += 1
    os.replace(target + ".tmp", target)
    print(f"andhrajyothy_{y}.csv: {len(files)} days, {n} stories")
write_progress()
print(open(PROGRESS, encoding="utf-8").read())
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "name": "python3"},
      "language_info": {"name": "python"}, "colab": {"provenance": []}}, "nbformat": 4, "nbformat_minor": 0}
json.dump(nb, open(os.path.join(HERE, "andhrajyothy_sitemaps.ipynb"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote andhrajyothy_sitemaps.ipynb with", len(cells), "cells")
