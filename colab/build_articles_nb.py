"""Builds kcr_articles.ipynb. Run: python3 build_articles_nb.py"""
import json
cells = []
def md(s): cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})
def code(s): cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})

md(r"""
# KCR article text: decode every collected link and download the article, fast

Run this after `kcr_google_news.ipynb` has collected `items.jsonl`. It does **not** collect again.

**What it does**
1. Loads `items.jsonl` and removes duplicates.
2. Decodes the Google News links to real article addresses, several at a time (resumes from `decoded.jsonl`).
3. Downloads each article with many threads at once, but only a few at a time per news site, and extracts title, date, text, the main image link and inline image links (links only, no photos are copied).
4. Saves every 1,000 articles as one file: `MyDrive/political-intell/kcr/articles/part-00001.jsonl`, `part-00002.jsonl` and so on.

**How to run:** Runtime > Run all. If Colab disconnects, run all again: decoded links and saved parts are skipped.

If Google starts refusing decodes (it did after about 3,900 links in the first full run), decoding stops by itself
and the notebook goes on to download the articles decoded so far. To decode the rest: Runtime > Disconnect and
delete runtime, then Run all again. Failed links are retried.
At most the last unsaved part (under 1,000 articles) is fetched again.

Rows with `short_text = true` (under 400 characters) or an `error` are the ones to retry later with a real browser (Playwright).
""")

code(r"""
!pip -q install trafilatura googlenewsdecoder
""")

code(r"""
# ---------- Settings ----------
PERSON = "kcr"
DRIVE_DIR = "/content/drive/MyDrive/political-intell"

DECODE_WORKERS = 4      # decodes at once. A first full run at 8 was refused by Google after about 3,900 links
FETCH_WORKERS = 30      # article downloads at once, across all sites
PER_SITE = 3            # article downloads at once for any one news site
SHARD_SIZE = 1000       # articles per saved file
SHORT_TEXT = 400        # texts shorter than this get short_text = true
TIMEOUT = 25            # seconds per article download
RETRY_ERRORS = False    # True = try again the articles that failed with an error in an earlier run
""")

code(r"""
import os, re, json, time, glob, random, threading, urllib.parse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
try:
    from google.colab import drive
    drive.mount("/content/drive")
    BASE = DRIVE_DIR
except ImportError:
    BASE = os.path.abspath("political-intell-out")
OUT = os.path.join(BASE, PERSON)
ART = os.path.join(OUT, "articles")
os.makedirs(ART, exist_ok=True)
P = lambda name: os.path.join(OUT, name)

def load_jsonl(path):
    out = []
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass   # half-written last line after a disconnect
    return out

# Same dedupe as Step 2 of kcr_google_news.ipynb: one row per Google News item.
by_guid = {}
for it in load_jsonl(P("items.jsonl")):
    g = it.get("guid") or it.get("gnews_link")
    if not g:
        continue
    row = by_guid.setdefault(g, {k: it.get(k) for k in ("guid", "gnews_link", "title", "source", "source_site",
                                                          "published_utc", "date_ist")})
    row.setdefault("editions", set()).add(it.get("edition"))
    row.setdefault("aliases", set()).add(it.get("alias") or it.get("query_key"))
for r in by_guid.values():
    r["guid"] = r["guid"] or r["gnews_link"]
    r["editions"] = "|".join(sorted(x for x in r["editions"] if x))
    r["aliases"] = "|".join(sorted(x for x in r["aliases"] if x))
print(len(by_guid), "unique Google News items")
""")

code(r"""
# ---------- Decode links, several at a time (resumable) ----------
from googlenewsdecoder import gnewsdecoder

decoded = {}
for r in load_jsonl(P("decoded.jsonl")):
    if r.get("url") or r["guid"] not in decoded:
        decoded[r["guid"]] = r
todo = [g for g in by_guid if not (decoded.get(g) or {}).get("url")]
print(f"{len(todo)} links to decode, {len(by_guid) - len(todo)} already decoded")

lock = threading.Lock()
pause_until = [0.0]
stop = threading.Event()
recent = []            # last results, True = decoded
pauses = [0]

def decode(g):
    while time.time() < pause_until[0] and not stop.is_set():
        time.sleep(5)
    if stop.is_set():
        return None
    try:
        r = gnewsdecoder(by_guid[g]["gnews_link"], interval=1)
        ok = r.get("success", r.get("status"))
        rec = {"guid": g, "url": r.get("decoded_url") if ok else None, "error": None if ok else r.get("message")}
    except Exception as e:
        rec = {"guid": g, "url": None, "error": repr(e)[:200]}
    with lock:
        if stop.is_set():
            return None
        recent.append(bool(rec["url"]))
        del recent[:-60]
        if len(recent) == 60 and sum(recent) < 30:
            recent.clear()
            pauses[0] += 1
            if pauses[0] > 2:
                # Google is refusing this machine. Don't write these failures; stop and download what we have.
                stop.set()
                print("Google keeps refusing decodes from this Colab machine, so decoding stops here.\n"
                      "The next cell downloads the articles decoded so far. To decode the rest later:\n"
                      "Runtime > Disconnect and delete runtime, then Run all (a new machine usually gets through).")
                return None
            print(f"  more than half of the last 60 failed; pausing decoding for 10 minutes (pause {pauses[0]} of 2)")
            pause_until[0] = time.time() + 600
        if rec["url"]:
            pauses[0] = 0
        with open(P("decoded.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        decoded[g] = rec
    return rec

t0, done_n = time.time(), 0
with ThreadPoolExecutor(DECODE_WORKERS) as ex:
    for fut in as_completed([ex.submit(decode, g) for g in todo]):
        if fut.result() is None:
            continue
        done_n += 1
        if done_n % 1000 == 0:
            rate = done_n / (time.time() - t0)
            print(f"  {done_n}/{len(todo)} tried, {rate:.1f} per second, about {(len(todo)-done_n)/rate/60:.0f} min left")
ok_n = sum(1 for g in by_guid if (decoded.get(g) or {}).get("url"))
print(f"Decoded {ok_n} of {len(by_guid)}. Run this cell again to retry the failures.")
""")

code(r"""
# ---------- Download and extract articles, saved in parts of 1,000 (resumable) ----------
import requests, trafilatura
from lxml import etree

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
OG_RE = re.compile(r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\'][^>]*>', re.I)
CONTENT_RE = re.compile(r'content=["\']([^"\']+)["\']', re.I)

def main_image(html, base):
    for m in OG_RE.finditer(html):
        c = CONTENT_RE.search(m.group(0))
        if c:
            return urllib.parse.urljoin(base, c.group(1).strip())
    return None

def extract(html, url):
    meta = trafilatura.bare_extraction(html, url=url, with_metadata=True, favor_precision=True) or {}
    if not isinstance(meta, dict):          # newer trafilatura returns a Document object
        meta = meta.as_dict()
    xml = trafilatura.extract(html, url=url, include_images=True, output_format="xml", favor_precision=True)
    inline = []
    if xml:
        try:
            for g in etree.fromstring(xml.encode("utf-8")).iter("graphic"):
                src = g.get("src")
                if src and not src.startswith("data:"):
                    inline.append(urllib.parse.urljoin(url, src))
        except etree.XMLSyntaxError:
            pass
    text = meta.get("text") or ""
    return {"article_title": meta.get("title"), "article_date": meta.get("date"), "author": meta.get("author"),
            "text": text, "text_chars": len(text), "short_text": len(text) < SHORT_TEXT,
            "main_image": main_image(html, url) or meta.get("image"), "inline_images": list(dict.fromkeys(inline))}

site_slots = defaultdict(lambda: threading.Semaphore(PER_SITE))
session = requests.Session()
session.headers["User-Agent"] = UA

def fetch(g):
    r = by_guid[g]
    url = decoded[g]["url"]
    host = urllib.parse.urlparse(url).hostname or ""
    out = {"guid": g, "url": url, "site": host, **{k: r[k] for k in ("title", "source", "published_utc", "date_ist",
                                                                    "editions", "aliases")}}
    with site_slots[host]:
        try:
            resp = session.get(url, timeout=TIMEOUT)
            out["status"] = resp.status_code
            out["final_url"] = resp.url
            if resp.status_code >= 400:
                raise RuntimeError(f"HTTP {resp.status_code}")
            resp.encoding = resp.encoding if resp.encoding and resp.encoding.lower() != "iso-8859-1" else resp.apparent_encoding
            out.update(extract(resp.text, resp.url), error=None)
        except Exception as e:
            out.update(text="", text_chars=0, short_text=True, main_image=None, inline_images=[], error=repr(e)[:200])
        time.sleep(random.random())         # small jitter per site
    return out

# What is already saved?
saved = {}
for path in sorted(glob.glob(os.path.join(ART, "part-*.jsonl"))):
    for a in load_jsonl(path):
        saved[a["guid"]] = a
retry = {g for g, a in saved.items() if RETRY_ERRORS and a.get("error")}
todo = [g for g in by_guid if (decoded.get(g) or {}).get("url") and (g not in saved or g in retry)]
# Spread sites out so the 30 threads aren't all waiting on one site.
random.seed(1); random.shuffle(todo)
print(f"{len(saved)} articles already saved, {len(todo)} to download")

part_no = len(glob.glob(os.path.join(ART, "part-*.jsonl")))
buffer = []
def flush():
    global part_no, buffer
    if not buffer:
        return
    part_no += 1
    path = os.path.join(ART, f"part-{part_no:05d}.jsonl")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for a in buffer:
            f.write(json.dumps(a, ensure_ascii=False) + "\n")
    os.replace(tmp, path)
    print(f"  saved {path} ({len(buffer)} articles)")
    buffer = []

t0, n, stats = time.time(), 0, Counter()
with ThreadPoolExecutor(FETCH_WORKERS) as ex:
    futs = [ex.submit(fetch, g) for g in todo]
    for fut in as_completed(futs):
        a = fut.result()
        buffer.append(a); n += 1
        stats["error" if a["error"] else ("short" if a["short_text"] else "ok")] += 1
        if len(buffer) >= SHARD_SIZE:
            flush()
            rate = n / (time.time() - t0)
            print(f"  {n}/{len(todo)} done, {rate:.1f} per second, {dict(stats)}")
flush()
print("Finished:", dict(stats))
""")

code(r"""
# ---------- Summary ----------
arts = [a for path in sorted(glob.glob(os.path.join(ART, "part-*.jsonl"))) for a in load_jsonl(path)]
latest = {a["guid"]: a for a in arts}      # a retried article replaces its earlier row
arts = list(latest.values())
print(len(arts), "articles saved in", len(glob.glob(os.path.join(ART, 'part-*.jsonl'))), "files")
print("  with text of", SHORT_TEXT, "characters or more:", sum(not a["short_text"] for a in arts))
print("  short text (retry later with Playwright):", sum(a["short_text"] and not a["error"] for a in arts))
print("  errors:", sum(bool(a["error"]) for a in arts))
print("  with a main image link:", sum(bool(a["main_image"]) for a in arts))
print("Sites with the most errors or short texts:")
bad = Counter(a["site"] for a in arts if a["error"] or a["short_text"])
for s, k in bad.most_common(15):
    tot = sum(1 for a in arts if a["site"] == s)
    print(f"  {s}: {k} of {tot}")
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "name": "python3"},
      "language_info": {"name": "python"}, "colab": {"provenance": []}}, "nbformat": 4, "nbformat_minor": 0}
json.dump(nb, open("kcr_articles.ipynb", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote kcr_articles.ipynb with", len(cells), "cells")
