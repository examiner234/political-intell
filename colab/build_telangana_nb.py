"""Builds telangana_news.ipynb. Run: python3 build_telangana_nb.py"""
import json
cells = []
def md(s): cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})
def code(s): cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})

md(r"""
# Telangana news by place, day by day (Google News RSS)

Gathers Google News items for Telangana, Hyderabad and major districts, in English and Telugu, **one day at a time**,
and decodes each link to the real article address while it gathers. By default it starts today and walks **backwards**
to 2014, so the most recent and densest years land first; set `DIRECTION = "forward"` to go the other way.

**Why by place and topic:** Google News can't search past dates by the hour, and a full-day "Telangana" search
returns only about 50 to 80 items. In our test, district and topic searches for the same day found about 3.5 times as
many articles (240 against 71 on June 4, 2024).

**How to run:** Runtime > Run all. If Colab disconnects, run all again: finished days are skipped.

**Where results land:** `MyDrive/political-intell/news/`
- `items/2026/2026-12.jsonl` and so on: one row per article, with IST date, title, source, decoded URL, the searches
  that found it, places named in the headline and rough topic tags.
- `days.jsonl`: one line per finished day (resume log). `undecoded` rows can be retried with the last cell.

**Time:** in testing a day took 2 to 3 minutes (about 275 articles found, 98% decoded), so a full 2014-to-today run takes about 8 days of Colab time, in pieces. Recent years come first.
""")

code(r"""
!pip -q install googlenewsdecoder
""")

code(r"""
# ---------- Settings (edit these) ----------
# English searches, English (India) edition. One search per place or topic, per day.
QUERIES_EN = [
    "Telangana", "Hyderabad", "Warangal", "Karimnagar", "Khammam", "Nizamabad", "Nalgonda",
    "Mahabubnagar", "Adilabad", "Sangareddy", "Siddipet", "Rangareddy",
    # topic searches found many extra articles in testing
    "Telangana Congress", "Telangana BRS", "Telangana BJP", "Telangana police", "Telangana High Court",
]
# Telugu searches, Telugu edition.
QUERIES_TE = [
    "తెలంగాణ", "హైదరాబాద్", "వరంగల్", "కరీంనగర్", "ఖమ్మం", "నిజామాబాద్", "నల్గొండ",
]
# Add mandals here when you have the list, for example "Gajwel", "Siddipet rural", "గజ్వేల్".
EXTRA_EN, EXTRA_TE = [], []

START = "2014-01-01"
END = None                  # None = yesterday
DIRECTION = "backward"      # "backward": newest day first (recommended); "forward": from START

FEED_PAUSE = 2.0            # seconds between searches (plus up to 1s jitter)
DECODE_WORKERS = 4          # link decodes at once
DECODE_WHILE_GATHERING = True
DRIVE_DIR = "/content/drive/MyDrive/political-intell"

# Rough tags from the headline, for filtering later. Edit freely.
PLACE_NAMES = {
    "Hyderabad": ["hyderabad", "హైదరాబాద్", "secunderabad"], "Warangal": ["warangal", "వరంగల్", "hanamkonda"],
    "Karimnagar": ["karimnagar", "కరీంనగర్"], "Khammam": ["khammam", "ఖమ్మం"], "Nizamabad": ["nizamabad", "నిజామాబాద్"],
    "Nalgonda": ["nalgonda", "నల్గొండ", "నల్లగొండ"], "Mahabubnagar": ["mahabubnagar", "మహబూబ్‌నగర్", "మహబూబ్ నగర్"],
    "Adilabad": ["adilabad", "ఆదిలాబాద్"], "Sangareddy": ["sangareddy", "సంగారెడ్డి"], "Siddipet": ["siddipet", "సిద్దిపేట"],
    "Rangareddy": ["rangareddy", "ranga reddy", "రంగారెడ్డి"], "Medak": ["medak", "మెదక్"],
}
TOPICS = {
    "politics": ["congress", "brs", "bjp", "trs", "aimim", "election", "mla", "mp ", "minister", "కాంగ్రెస్", "బీఆర్ఎస్", "బీజేపీ", "ఎన్నిక", "ఎమ్మెల్యే", "మంత్రి"],
    "crime": ["police", "arrest", "murder", "theft", "fraud", "cyber", "పోలీస్", "అరెస్ట్", "హత్య", "మోసం"],
    "courts": ["high court", "supreme court", "court", "హైకోర్టు", "కోర్టు"],
    "farmers": ["farmer", "crop", "paddy", "rythu", "irrigation", "రైతు", "పంట", "వరి"],
    "welfare": ["scheme", "pension", "ration", "housing", "indiramma", "పథకం", "పింఛన్", "రేషన్"],
    "health": ["hospital", "health", "dengue", "doctor", "ఆసుపత్రి", "వైద్య"],
    "education": ["school", "college", "university", "exam", "students", "పాఠశాల", "విద్యార్థ", "పరీక్ష"],
    "infrastructure": ["metro", "road", "flyover", "musi", "water", "power", "మెట్రో", "రోడ్డు", "నీటి", "విద్యుత్"],
    "weather": ["rain", "flood", "heatwave", "వర్ష", "వరద", "ఎండ"],
}
""")

code(r"""
import os, re, json, time, random, threading, urllib.parse, urllib.request, urllib.error
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from concurrent.futures import ThreadPoolExecutor
try:
    from google.colab import drive
    drive.mount("/content/drive")
    BASE = DRIVE_DIR
except ImportError:
    BASE = os.path.abspath("political-intell-out")
OUT = os.path.join(BASE, "news")
os.makedirs(os.path.join(OUT, "items"), exist_ok=True)
P = lambda *a: os.path.join(OUT, *a)
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
IST = timezone(timedelta(hours=5, minutes=30))
EDITIONS = {"en": ("en-IN", "IN", "IN:en"), "te": ("te", "IN", "IN:te")}

def load_jsonl(path):
    out = []
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out

def append_jsonl(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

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
                print(f"  Google answered {e.code}; waiting {60*(i+1)}s"); time.sleep(60 * (i + 1)); continue
            raise Refused(f"HTTP {e.code}")
        except Exception as e:
            if i == tries - 1:
                raise Refused(repr(e)[:200])
            time.sleep(10 * (i + 1))

def search_day(query, ed, day):
    hl, gl, ceid = EDITIONS[ed]
    q = f'"{query}" after:{day.isoformat()} before:{(day + timedelta(days=1)).isoformat()}'
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q, "hl": hl, "gl": gl, "ceid": ceid})
    items = []
    for it in ET.fromstring(fetch(url)).iter("item"):
        src = it.find("source")
        try:
            pub = parsedate_to_datetime(it.findtext("pubDate"))
        except (TypeError, ValueError):
            pub = None
        source = src.text.strip() if src is not None and src.text else ""
        title = (it.findtext("title") or "").strip()
        if source and title.endswith(" - " + source):
            title = title[: -len(" - " + source)]
        items.append({"guid": (it.findtext("guid") or "").strip() or (it.findtext("link") or "").strip(),
                      "gnews_link": (it.findtext("link") or "").strip(), "title": title, "source": source,
                      "source_site": src.get("url", "") if src is not None else "",
                      "published_utc": pub.astimezone(timezone.utc).isoformat() if pub else None,
                      "date_ist": pub.astimezone(IST).date().isoformat() if pub else None})
    return items

def tags(title, table):
    t = title.lower()
    return [k for k, words in table.items() if any(w in t for w in words)]
""")

code(r"""
# ---------- Decoding, with a stop when Google refuses ----------
from googlenewsdecoder import gnewsdecoder
dec_state = {"fails": 0, "pauses": 0, "off": not DECODE_WHILE_GATHERING}

def decode_one(link):
    if dec_state["off"]:
        return None
    try:
        r = gnewsdecoder(link, interval=1)
        if r.get("success", r.get("status")):
            dec_state["fails"] = 0
            return r["decoded_url"]
    except Exception:
        pass
    dec_state["fails"] += 1
    return None

def decode_many(rows):
    todo = [r for r in rows if not r.get("url")]
    if not todo or dec_state["off"]:
        return
    with ThreadPoolExecutor(DECODE_WORKERS) as ex:
        for r, u in zip(todo, ex.map(lambda r: decode_one(r["gnews_link"]), todo)):
            r["url"] = u
    if dec_state["fails"] >= 30:          # 30 failures in a row: Google is refusing this machine
        dec_state["pauses"] += 1
        dec_state["fails"] = 0
        if dec_state["pauses"] > 2:
            dec_state["off"] = True
            print("Google keeps refusing decodes, so decoding is off for this run; gathering goes on.\n"
                  "Later: Runtime > Disconnect and delete runtime, then run the last cell to decode the rest.")
        else:
            print(f"  decodes failing; pausing 10 minutes (pause {dec_state['pauses']} of 2)"); time.sleep(600)
""")

code(r"""
# ---------- Gather, day by day ----------
end = date.fromisoformat(END) if END else date.today() - timedelta(days=1)
start = date.fromisoformat(START)
days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
if DIRECTION == "backward":
    days.reverse()
searches = [("en", q) for q in QUERIES_EN + EXTRA_EN] + [("te", q) for q in QUERIES_TE + EXTRA_TE]
search_key = "|".join(f"{e}:{q}" for e, q in searches)

done_days = {}
for r in load_jsonl(P("days.jsonl")):
    done_days[r["day"]] = r
seen = set()
for root, _, files in os.walk(P("items")):
    for fn in files:
        if fn.endswith(".jsonl"):
            for r in load_jsonl(os.path.join(root, fn)):
                seen.add(r["guid"])
print(f"{len(done_days)} days already done, {len(seen)} articles already saved; {len(searches)} searches per day")

errors_in_row = 0
for day in days:
    d = day.isoformat()
    if d in done_days and done_days[d].get("searches") == search_key:
        continue
    t0 = time.time()
    found, capped, failed = {}, [], []
    for ed, q in searches:
        try:
            items = search_day(q, ed, day)
            errors_in_row = 0
        except Refused as e:
            failed.append(f"{ed}:{q}"); errors_in_row += 1
            if errors_in_row >= 8:
                raise SystemExit("Google keeps refusing searches. Progress is saved; run all again in an hour.")
            continue
        finally:
            time.sleep(FEED_PAUSE + random.random())
        if len(items) >= 95:
            capped.append(f"{ed}:{q}")
        for it in items:
            # keep only items dated within a day of the search day (Google's day edge isn't midnight IST)
            if not it["published_utc"] or abs((date.fromisoformat(it["published_utc"][:10]) - day).days) > 1:
                continue
            row = found.setdefault(it["guid"], {**it, "searches": [], "edition": set()})
            row["searches"].append(f"{ed}:{q}"); row["edition"].add(ed)
    new = [r for g, r in found.items() if g not in seen]
    for r in new:
        r["edition"] = "|".join(sorted(r["edition"]))
        r["places"] = tags(r["title"], PLACE_NAMES)
        r["topics"] = tags(r["title"], TOPICS)
        r["url"] = None
    decode_many(new)
    by_month = {}
    for r in new:
        by_month.setdefault((r["date_ist"] or d)[:7], []).append(r)
    for m, rows in by_month.items():
        append_jsonl(P("items", m[:4], f"{m}.jsonl"), rows)
    seen.update(r["guid"] for r in new)
    rec = {"day": d, "searches": search_key if not failed else None, "found": len(found), "new": len(new),
           "decoded": sum(1 for r in new if r["url"]), "capped": capped, "failed": failed,
           "secs": round(time.time() - t0)}
    append_jsonl(P("days.jsonl"), [rec])
    done_days[d] = rec
    print(f"{d}: {len(found)} found, {len(new)} new, {rec['decoded']} decoded, {rec['secs']}s"
          + (f", capped: {capped}" if capped else "") + (f", failed: {len(failed)}" if failed else ""))
""")

code(r"""
# ---------- Optional: decode rows saved without a URL (run later, on a fresh machine if Google refused) ----------
dec_state.update(fails=0, pauses=0, off=False)
for root, _, files in os.walk(P("items")):
    for fn in sorted(files):
        if not fn.endswith(".jsonl"):
            continue
        path = os.path.join(root, fn)
        rows = load_jsonl(path)
        missing = [r for r in rows if not r.get("url")]
        if not missing:
            continue
        decode_many(missing)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        os.replace(tmp, path)
        print(f"{fn}: decoded {sum(1 for r in missing if r.get('url'))} of {len(missing)}")
        if dec_state["off"]:
            break
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "name": "python3"},
      "language_info": {"name": "python"}, "colab": {"provenance": []}}, "nbformat": 4, "nbformat_minor": 0}
json.dump(nb, open("telangana_news.ipynb", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote telangana_news.ipynb with", len(cells), "cells")
