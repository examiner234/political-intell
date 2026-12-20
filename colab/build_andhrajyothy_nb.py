"""Builds andhrajyothy_sitemaps.ipynb. Run: python3 build_andhrajyothy_nb.py
The URL rules live in aj_core.py (tested by test_aj_core.py); this script pastes them into the notebook."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
CORE = open(os.path.join(HERE, "aj_core.py"), encoding="utf-8").read()
BRANCH = "claude/project-thread-6ac8ey"

cells = []
def md(s): cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})
def code(s): cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})

md(r"""
# Andhra Jyothy, day by day from today backwards (sitemaps)

Andhra Jyothy publishes one sitemap file per day, for example
`https://www.andhrajyothy.com/sitemaps/post-sitemap-2024/post-sitemap-2024-02-23.xml` (about 300 stories that day).
This notebook changes only the date, starts **today** and walks **backwards** one day at a time, so the latest story
of every topic is saved first and the run is useful wherever it stops.

**How each address is laid out** (read from the 23 Feb 2024 file):

| Address shape | What it is |
|---|---|
| `/2024/andhra-pradesh/krishna/congress-protest-1215351.html` | Andhra, district story (old 13 districts as the folder) |
| `/2024/andhra-pradesh/sharmila-arrested-1215447.html` | Andhra, state level |
| `/2024/telangana/nalgonda/...-1215311.html` | Telangana, district story (old 10 districts) |
| `/2024/telangana/adilabad/kumaram-bheem-asifabad-...-1215567.html` | newer district named at the start of the title words |
| `/2024/videos/abn-videos/...-anr-1215467.html` | ABN video page |
| `/2024/national/...`, `/international/`, `/politics/`, `/elections/lok-sabha/`, `/editorial/` | other sections |
| `/2024/sports/cricket-news/`, `/business/`, `/navya/health-tips/`, `/prathyekam/`, `/health/`, `/nri/` | non-political sections |

The last number is the story id. A short code before it (`anr`, `pvch`, `suchi`, `vk`, `sri` ...) marks web-desk
stories; print-edition district stories have none. Mandals are **not** in the address: the notebook guesses them from
the English title words (`mandal_hint`), and the optional article step reads the dateline (`హైదరాబాద్:`).
The sitemap has no Telugu headline, only a Telugu photo caption; the Telugu headline comes from the article step.

**How to run:** Runtime > Run all. First comes a quick test of one whole day (CSV to Drive); it stops there while `ONLY_ONE_DAY = True`. Step 1 prints the layout of one day so you can check the rules. Step 2 gathers every day's links (fast), step 3 reads the story pages newest first (slow, polite).
If Colab disconnects, run all again: finished days are skipped.

**Where results land:** `MyDrive/political-intell/andhrajyothy/`
- `items/2026/2026-12.jsonl` ...: one row per story (id, address, date and time, section, state, district,
  newer-district and mandal hints, desk code, photo and Telugu caption).
- `leaders` column: politicians named in the Telugu photo caption or the English title words, matched to our
  AP + Telangana candidate list (with person id). A hint, not checked by hand.
- `leader_photos.csv` (step 5): one row per photo whose caption names exactly one leader, a starting list of
  labelled photos for face recognition later. Only addresses are saved; no photos are downloaded.
- `days.jsonl`: one line per finished day (resume log, with counts).
- `articles/...` (step 3): Telugu headline, published time, main photo, description, dateline place, full text,
  leaders named, YouTube ids on the page. (The site's WordPress API is closed, and the page's JSON-LD has no full
  text, so the text is read from the page with trafilatura.)
- `videos.jsonl` (optional step 4): entries from the site's video sitemaps.
""")

code(r"""
!pip -q install trafilatura
""")

code(r"""
# ---------- Settings (edit these) ----------
ONE_DAY = None                # quick test: one whole day; None = yesterday (India time), or e.g. "2026-12-19"
ONLY_ONE_DAY = True           # True: stop after the one-day test. False: go on and walk back day by day.
SAMPLE_DAY = "2024-02-23"     # day used in step 1 to print the address layout
END = None                    # newest day to gather; None = today (India time)
STOP_AT = "2014-06-02"        # oldest day to gather (walks back to this or to where the archive ends)
STOP_AFTER_MISSING = 30       # stop when this many days in a row have no sitemap (end of archive)
SITEMAP_PAUSE = 1.5           # seconds between sitemap downloads (plus up to 1s jitter)

# Step 3: fetch article pages for full text. Slow (one page every ARTICLE_PAUSE seconds).
ARTICLE_SCOPES = ["andhra", "telangana", "politics"]   # which stories to fetch text for
ARTICLE_PAUSE = 1.5
ARTICLE_MAX_PER_RUN = 3000


DRIVE_DIR = "/content/drive/MyDrive/political-intell"
RAW = "https://raw.githubusercontent.com/examiner234/political-intell/""" + BRANCH + r"""/colab/data/"
MANDALS_CSV = RAW + "mandals_ap_tg.csv"
PEOPLE_TSV = RAW + "people_ap_tg.tsv"        # AP + Telangana MLA/MP candidates, for the leaders column
SITE = "https://www.andhrajyothy.com"
""")

code("# ---------- Address rules (same code as colab/aj_core.py in the repo) ----------\n" + CORE)

code(r"""
# ---------- Setup ----------
import os, io, csv, json, time, random, urllib.request, urllib.error
from datetime import date, datetime, timedelta, timezone
try:
    from google.colab import drive
    drive.mount("/content/drive")
    BASE = DRIVE_DIR
except ImportError:
    BASE = os.path.abspath("political-intell-out")
OUT = os.path.join(BASE, "andhrajyothy")
os.makedirs(os.path.join(OUT, "items"), exist_ok=True)
P = lambda *a: os.path.join(OUT, *a)
IST = timezone(timedelta(hours=5, minutes=30))
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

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

def fetch(url, tries=4, want_headers=False):
    # Returns bytes (or (bytes, headers)); None when the page does not exist (404/410).
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "te,en;q=0.8"})
            with urllib.request.urlopen(req, timeout=40) as r:
                body = r.read()
                return (body, dict(r.headers)) if want_headers else body
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return None
            if e.code in (429, 500, 502, 503, 504) and i < tries - 1:
                wait = 30 * (i + 1); print(f"  site answered {e.code}; waiting {wait}s"); time.sleep(wait); continue
            raise Refused(f"HTTP {e.code} for {url}")
        except Exception as e:
            if i == tries - 1:
                raise Refused(repr(e)[:200])
            time.sleep(10 * (i + 1))

try:
    MANDAL_INDEX = build_mandal_index(list(csv.DictReader(io.StringIO(fetch(MANDALS_CSV).decode("utf-8")))))
    print(f"mandal names loaded: {len(MANDAL_INDEX)}")
    MANDAL_ROWS = list(csv.DictReader(io.StringIO(fetch(MANDALS_CSV).decode("utf-8"))))
except Exception as e:
    MANDAL_INDEX, MANDAL_ROWS = None, []
    print("mandal list not loaded, mandal_hint will be empty:", e)
try:
    PEOPLE = list(csv.DictReader(io.StringIO(fetch(PEOPLE_TSV).decode("utf-8")), delimiter="\t"))
    places = [m["mandal"] for m in MANDAL_ROWS] + [m["district"] for m in MANDAL_ROWS] + [p["latest_constituency"] for p in PEOPLE]
    LEADERS = build_leader_index(PEOPLE, places)
    print(f"leaders loaded: {len(PEOPLE)} people, {len(LEADERS[0])} name forms")
except Exception as e:
    LEADERS = None
    print("leader list not loaded, leaders column will be empty:", e)

def leaders_for(captions, slug):
    if not LEADERS:
        return []
    return find_leaders(LEADERS, [c for c in captions if c], slug_tokens(slug or ""))
""")

code(r"""
# ---------- Helpers: day sitemaps and story pages ----------
import html as _html
def strip_html(s):
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()

def day_sitemap_url(d):
    return f"{SITE}/sitemaps/post-sitemap-{d.year}/post-sitemap-{d.isoformat()}.xml"


_year_cache = {}
def year_rows(y):
    # The year file (post-sitemap-YYYY.xml) is either a list of day files or one big list of stories.
    if y not in _year_cache:
        body = fetch(f"{SITE}/sitemaps/post-sitemap-{y}.xml")
        _year_cache[y] = parse_sitemap(body) if body else (None, [])
        time.sleep(SITEMAP_PAUSE)
    return _year_cache[y]

def get_day(d):
    # One day's story rows: the dated file first; if the site names it differently (e.g. this year),
    # look the day up in the year file. None means no sitemap for that day.
    body = fetch(day_sitemap_url(date.fromisoformat(d)))
    if body is not None:
        return parse_sitemap(body)[1]
    kind, rows = year_rows(int(d[:4]))
    if kind == "index":
        parts = [r["loc"] for r in rows if d in r["loc"]]
        if not parts:
            return None
        out = []
        for loc in parts:
            b = fetch(loc)
            if b:
                out += parse_sitemap(b)[1]
        return out
    if kind == "urlset":
        got = [r for r in rows if (r.get("lastmod") or "")[:10] == d]
        return got or None
    return None


# Page text comes as: headline / "ABN , Publish Date - ... " / summary / body ("place: ...") / "ఇవీ చదవండి:" + related headlines.
READ_MORE = re.compile(r"^(ఇవీ చదవండి|ఇవి కూడా చదవండి|ఇవీ చదవండి|ఇది కూడా చదవండి|మరిన్ని వార్తలు|Also Read|Read Also)")
def clean_text(text, title=None, summary=None):
    lines = [l.strip() for l in (text or "").split("\n") if l.strip()]
    body, related, source_line, cut = [], [], None, False
    for l in lines:
        if cut:
            related.append(l); continue
        if READ_MORE.match(l):
            cut = True; continue
        if title and l == title.strip():
            continue
        if source_line is None and "Publish Date" in l and len(l) < 150:
            source_line = l; continue
        if summary and l == summary.strip():
            continue                      # summary is kept in its own column, not twice in the body
        body.append(l)
    dm = re.match(r"^\s*([^:]{2,40}?)\s*:\s", body[0]) if body else None
    dateline = dm.group(1).strip() if dm and len(dm.group(1).split()) <= 6 else None
    # "హైదరాబాద్, ఫిబ్రవరి 22 (ఆంధ్రజ్యోతి)" -> place "హైదరాబాద్"; "ఇంటర్నెట్ డెస్క్" stays as it is
    place = re.split(r"[,(]", dateline)[0].strip() if dateline else None
    return {"body": "\n".join(body), "dateline": place, "dateline_full": dateline, "source_line": source_line, "related": related[:10]}

try:
    import trafilatura
except ImportError:
    trafilatura = None

def meta(h, name):
    m = re.search(r'<meta[^>]+(?:property|name)=["\']' + re.escape(name) + r'["\'][^>]+content=["\']([^"\']*)', h, re.I)
    if not m:
        m = re.search(r'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']' + re.escape(name) + r'["\']', h, re.I)
    return _html.unescape(m.group(1)).strip() if m else None

def read_article(url):
    body = fetch(url)
    if body is None:
        return None
    h = body.decode("utf-8", "replace")
    text = None
    if trafilatura:
        text = trafilatura.extract(h, include_comments=False, include_tables=False)
    if not text:
        m = re.search(r'"articleBody"\s*:\s*"((?:[^"\\]|\\.)*)"', h)
        text = json.loads('"' + m.group(1) + '"') if m else strip_html(" ".join(re.findall(r"<p[^>]*>(.*?)</p>", h, re.S)))
    title = meta(h, "og:title") or (re.search(r"<h1[^>]*>(.*?)</h1>", h, re.S) and strip_html(re.search(r"<h1[^>]*>(.*?)</h1>", h, re.S).group(1)))
    summary = meta(h, "og:description") or meta(h, "description")
    c = clean_text(text, title, summary)
    return {"title_te": title, "summary": summary, "source_line": c["source_line"],
            "published": meta(h, "article:published_time"), "modified": meta(h, "article:modified_time"),
            "image": meta(h, "og:image"), "author": meta(h, "author"), "keywords": meta(h, "keywords") or meta(h, "news_keywords"),
            "dateline": c["dateline"], "dateline_full": c["dateline_full"], "text": c["body"], "related": c["related"],
            "youtube_ids": sorted(set(re.findall(r"(?:youtube(?:-nocookie)?\.com/(?:embed/|watch\?v=)|youtu\.be/)([A-Za-z0-9_-]{11})", h)))}

""")

md(r"""
## Quick test: one whole day
Takes the sitemap of `ONE_DAY`, reads **every** story of that day (all sections), and writes one CSV to Drive:
`andhrajyothy/one_day/<day>.csv`. About 300 stories, one page every `ARTICLE_PAUSE` seconds (roughly 10 to 15 minutes).
With `ONLY_ONE_DAY = True` the notebook stops after this step.
""")

code(r"""
one = ONE_DAY or (datetime.now(IST).date() - timedelta(days=1)).isoformat()
rows = get_day(one) or []
print(f"{one}: {len(rows)} stories in the sitemap")
out_rows = []
for i, r in enumerate(rows):
    c = classify(r["loc"], MANDAL_INDEX)
    a = {}
    try:
        a = read_article(r["loc"]) or {}
    except Refused as e:
        print("  refused:", e)
    time.sleep(ARTICLE_PAUSE + random.random())
    caps = [im["caption"] for im in r.get("images") or [] if im.get("caption")]
    out_rows.append({
        "day": one, "id": c["id"], "url": r["loc"], "section": c["section"], "sub": c["sub"], "media": c["media"],
        "scope": c["scope"], "state": c["state"], "district_old": c["district_old"],
        "district_new_hint": c["district_new_hint"], "mandal_hint": c["mandal_hint"], "desk_tag": c["desk_tag"],
        "lastmod": r.get("lastmod"), "published": a.get("published"), "source_line": a.get("source_line"),
        "title_te": a.get("title_te"), "summary": a.get("summary"), "dateline": a.get("dateline"), "dateline_full": a.get("dateline_full"),
        "leaders": "; ".join(leaders_for(caps + [a.get("title_te"), a.get("summary")], c["slug"])),
        "image": a.get("image") or r.get("image_url"), "image_caption": "; ".join(caps),
        "body": a.get("text"), "body_chars": len(a.get("text") or ""),
        "youtube_ids": " ".join(a.get("youtube_ids") or []), "slug": c["slug"]})
    if i % 25 == 0:
        print(f"  {i+1}/{len(rows)}  {c['scope']:<10} {a.get('dateline') or '':<15} {(a.get('title_te') or '')[:60]}")
import pandas as pd
one_df = pd.DataFrame(out_rows)
os.makedirs(P("one_day"), exist_ok=True)
one_df.to_csv(P("one_day", f"{one}.csv"), index=False, encoding="utf-8-sig")
print(f"\nsaved {len(one_df)} stories to {P('one_day', one + '.csv')}")
if len(one_df):
    print(one_df["scope"].value_counts().to_string())
    print("\nstories with no text:", int((one_df["body_chars"] == 0).sum()))
    print("most common datelines:", one_df["dateline"].value_counts().head(15).to_dict())
one_df.head(10)
""")

code(r"""
if ONLY_ONE_DAY:
    raise SystemExit("One-day test done. To walk back day by day, set ONLY_ONE_DAY = False in the settings cell and Run all.")
""")

md(r"""
## Step 1. Check the layout: the site's sitemap list, the archive, and one day's addresses
""")

code(r"""
def show_index(url, n=8):
    body = fetch(url)
    if body is None:
        print(url, "-> not found"); return []
    kind, rows = parse_sitemap(body)
    print(f"{url} -> {kind}, {len(rows)} entries")
    for r in rows[:n]:
        print("   ", r["loc"], r.get("lastmod") or "")
    if len(rows) > n:
        print("    ...");  [print("   ", r["loc"]) for r in rows[-3:]]
    return rows

top = show_index(SITE + "/sitemaps/sitemap-index.xml")
archive = show_index(SITE + "/sitemaps/archive-index.xml")
years = sorted({int(m) for r in archive for m in re.findall(r"post-sitemap-(\d{4})", r["loc"])})
print("\nyears in the archive:", years)

sample = date.fromisoformat(SAMPLE_DAY)
kind, rows = parse_sitemap(fetch(day_sitemap_url(sample)))
recs = [classify(r["loc"], MANDAL_INDEX) for r in rows]
rep = structure_report(recs)
print(f"\n{SAMPLE_DAY}: {len(recs)} addresses")
for name in ["shapes", "media", "scope", "sections", "districts", "desk_code"]:
    print(f"\n{name}:")
    for k, v in rep[name].most_common(40):
        print(f"  {v:4d}  {k}")
last_words = Counter(slug_tokens(r["slug"] or "")[-1] for r in recs if r["slug"])
print("\nmost common last title words (new desk codes show up here; add them to DESK_TAGS):")
print("  ", last_words.most_common(25))
unknown = sorted({r["sub"] for r in recs if r["state"] and r["district_old"] and r["sub"].split("/")[0] not in OLD_DISTRICTS[r["section"]]})
print("\ndistrict folders not in the known list:", unknown or "none")
print("\nexamples with a mandal guess:")
for r in [r for r in recs if r["mandal_hint"]][:10]:
    print("  ", r["slug"][:70], "->", r["mandal_hint"])
""")

md(r"""
## Step 2. Gather every day's sitemap, newest first
""")

code(r"""
end = date.fromisoformat(END) if END else datetime.now(IST).date()
stop = date.fromisoformat(STOP_AT)
if years:
    stop = max(stop, date(min(years), 1, 1))
done = {r["day"]: r for r in load_jsonl(P("days.jsonl"))}
seen = set()
for root, _, files in os.walk(P("items")):
    for fn in files:
        if fn.endswith(".jsonl"):
            seen.update(r["id"] or r["url"] for r in load_jsonl(os.path.join(root, fn)))
print(f"{len(done)} days done, {len(seen)} stories saved; walking {end} back to {stop}")

missing_in_row, day = 0, end
while day >= stop:
    d = day.isoformat()
    day -= timedelta(days=1)
    if d in done and done[d].get("status") in ("ok", "missing") and d < (end - timedelta(days=2)).isoformat():
        continue          # finished earlier (the newest two days are re-read, they may still grow)
    t0 = time.time()
    try:
        rows = get_day(d)
    except Refused as e:
        print(d, "refused:", e, "- progress is saved; run again later."); break
    finally:
        time.sleep(SITEMAP_PAUSE + random.random())
    if rows is None:
        missing_in_row += 1
        append_jsonl(P("days.jsonl"), [{"day": d, "status": "missing"}])
        print(d, "no sitemap")
        if missing_in_row >= STOP_AFTER_MISSING:
            print(f"{STOP_AFTER_MISSING} days in a row without a sitemap: the archive seems to end here."); break
        continue
    missing_in_row = 0
    new = []
    for r in rows:
        c = classify(r["loc"], MANDAL_INDEX)
        key = c["id"] or c["url"]
        if key in seen:
            continue
        seen.add(key)
        c.update({"sitemap_day": d, "lastmod": r.get("lastmod"), "date_ist": (r.get("lastmod") or d)[:10],
                  "image_url": r.get("image_url"), "image_caption": r.get("image_caption"),
                  "leaders": leaders_for([i["caption"] for i in r.get("images") or []], c["slug"]),
                  "images": r.get("images") or [], "image_upload_day": (re.search(r"/(\d{8})/", r.get("image_url") or "") or [None, None])[1]})
        new.append(c)
    append_jsonl(P("items", d[:4], f"{d[:7]}.jsonl"), new)
    cnt = Counter(c["scope"] for c in new)
    rec = {"day": d, "status": "ok", "in_sitemap": len(rows), "new": len(new), "andhra": cnt["andhra"],
           "telangana": cnt["telangana"], "national": cnt["national"], "politics": cnt["politics"],
           "video": sum(1 for c in new if c["media"] == "video"), "secs": round(time.time() - t0, 1)}
    append_jsonl(P("days.jsonl"), [rec])
    print(f'{d}: {len(rows)} in sitemap, {len(new)} new (AP {rec["andhra"]}, TG {rec["telangana"]}, '
          f'national {rec["national"]}, politics {rec["politics"]}, video {rec["video"]})')
""")

md(r"""
## Step 3. Article pages: Telugu headline, published time, dateline place, full text
Fetches pages for the scopes in `ARTICLE_SCOPES`, newest first, one every `ARTICLE_PAUSE` seconds.
Skips stories already saved. Run it as many times as you like.
""")

code(r"""
have = set()
for root, _, files in os.walk(P("articles")):
    for fn in files:
        have.update(r["id"] for r in load_jsonl(os.path.join(root, fn)))
todo = []
for root, _, files in os.walk(P("items")):
    for fn in files:
        todo += [r for r in load_jsonl(os.path.join(root, fn))
                 if r["scope"] in ARTICLE_SCOPES and r["media"] == "article" and r["id"] not in have]
todo.sort(key=lambda r: (r["lastmod"] or r["sitemap_day"]), reverse=True)
print(f"{len(todo)} stories to read, {len(have)} already read; this run reads up to {ARTICLE_MAX_PER_RUN}")
fails = 0
for i, r in enumerate(todo[:ARTICLE_MAX_PER_RUN]):
    try:
        a = read_article(r["url"])
        fails = 0
    except Refused as e:
        fails += 1; print("  refused:", e)
        if fails >= 10: print("The site keeps refusing; progress is saved. Run this step again later."); break
        continue
    finally:
        time.sleep(ARTICLE_PAUSE + random.random())
    if a:
        append_jsonl(P("articles", r["sitemap_day"][:4], f'{r["sitemap_day"][:7]}.jsonl'),
                     [{"id": r["id"], "url": r["url"], "sitemap_day": r["sitemap_day"], "state": r["state"],
                       "district_old": r["district_old"],
                       "leaders": leaders_for([a.get("title_te"), a.get("summary")], r["slug"]), **a}])
    if i % 50 == 0:
        print(i, r["sitemap_day"], (a or {}).get("dateline"), "|", ((a or {}).get("title_te") or "")[:60])
""")

md(r"""
## Step 4 (optional). Video sitemaps
Saves every entry in the site's video sitemaps to `videos.jsonl`, with the YouTube id where the player is YouTube.
Useful later for matching a leader's quote to the exact video.
""")

code(r"""
vid_maps = [r["loc"] for r in top + archive if "video" in r["loc"]]
print(len(vid_maps), "video sitemaps")
have_v = {r["url"] for r in load_jsonl(P("videos.jsonl"))}
for vm in vid_maps:
    body = fetch(vm)
    if body is None: continue
    kind, rows = parse_sitemap(body)
    if kind == "index":
        vid_maps += [r["loc"] for r in rows if r["loc"] not in vid_maps]; continue
    out = []
    for r in rows:
        if r["loc"] in have_v: continue
        c = classify(r["loc"], MANDAL_INDEX)
        out.append({"url": r["loc"], "id": c["id"], "section": c["section"], "sub": c["sub"], "lastmod": r.get("lastmod"),
                    "title": r.get("video_title") or r.get("news_title"), "description": r.get("video_description"),
                    "player": r.get("video_player"), "content": r.get("video_content"),
                    "published": r.get("video_published"), "duration_s": r.get("video_duration"),
                    "youtube_id": youtube_id(r.get("video_player")) or youtube_id(r.get("video_content"))})
        have_v.add(r["loc"])
    append_jsonl(P("videos.jsonl"), out)
    print(vm, "->", len(out), "new videos")
    time.sleep(SITEMAP_PAUSE)
""")

md(r"""
## Step 5. Summary: stories per month by state, and the busiest districts
""")

code(r"""
import pandas as pd
rows = []
for root, _, files in os.walk(P("items")):
    for fn in files:
        rows += load_jsonl(os.path.join(root, fn))
df = pd.DataFrame(rows)
if len(df):
    df["month"] = df["sitemap_day"].str[:7]
    print(pd.crosstab(df["month"], df["scope"]).sort_index(ascending=False).head(24).to_string())
    print("\nbusiest districts (old district folders):")
    print(df[df["state"].notna()].groupby(["state", "district_old"], dropna=False).size().sort_values(ascending=False).head(30).to_string())
    print("\nnewer-district hints:", df["district_new_hint"].value_counts().head(20).to_dict())
    # Photos whose caption names exactly one leader: a label list for face recognition later.
    out = []
    for r in rows:
        for im in r.get("images") or []:
            names = leaders_for([im["caption"]], "") if im.get("caption") else []
            if len(names) == 1:
                out.append({"leader": names[0], "image_url": im["url"], "caption": im["caption"],
                            "story_url": r["url"], "day": r["sitemap_day"], "state": r["state"], "district_old": r["district_old"]})
    lp = pd.DataFrame(out)
    lp.to_csv(P("leader_photos.csv"), index=False)
    print(f"\nleader_photos.csv: {len(lp)} photos")
    if len(lp):
        print(lp["leader"].value_counts().head(30).to_string())
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "name": "python3"},
      "language_info": {"name": "python"}, "colab": {"provenance": []}}, "nbformat": 4, "nbformat_minor": 0}
json.dump(nb, open(os.path.join(HERE, "andhrajyothy_sitemaps.ipynb"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote andhrajyothy_sitemaps.ipynb with", len(cells), "cells")
