"""Builds kcr_timeline.ipynb. Run: python3 build_timeline_nb.py"""
import json
cells = []
def md(s): cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})
def code(s): cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})

md(r"""
# KCR timeline, step 2: from collected news to a dated timeline

Run this **after** `kcr_google_news.ipynb` has finished and written `kcr_news.csv`.
It reads only what that notebook saved in `MyDrive/political-intell/kcr/`.

**What it makes** (same folder):
1. `checks.txt`: how complete the collection is (rows per year and edition, months with no news, links not decoded).
2. `kcr_days.csv`: one row per day, with the number of articles and sources and that day's main headlines. Uses headlines only, no article downloads.
3. `kcr_flags.csv`: headlines that look like a party move, rename, arrest, swearing-in, resignation, result and so on. These are **candidates to review**, not facts.
4. `articles_sample.jsonl` and `kcr_quotes.csv`: a **small sample first**. It downloads the article text for the busiest few days of each month and pulls out words the article puts in quotation marks, with a guess at the speaker. Raise `SAMPLE_DAYS_PER_MONTH` once the sample looks right.

Every step can be run again; the downloads resume where they stopped.

**It doesn't need every link decoded.** Steps 1 to 3 use headlines only, and step 4 decodes the few links it needs.
So if the collector's decoding step is slow, you can stop it and run this notebook anyway.
""")

code(r"""
!pip -q install trafilatura googlenewsdecoder
""")

code(r"""
# ---------- Settings ----------
PERSON = "kcr"
DRIVE_DIR = "/content/drive/MyDrive/political-intell"
SAMPLE_DAYS_PER_MONTH = 1      # busiest day per month whose articles get downloaded (small sample first: ~300 articles)
ARTICLES_PER_DAY = 2           # articles downloaded per chosen day
FETCH_PAUSE = 1.5              # seconds between article downloads
MIN_QUOTE_CHARS = 25

# Names that point to KCR when they appear next to a quote. Edit freely.
SPEAKER_NAMES = ["KCR", "Chandrashekar Rao", "Chandrasekhar Rao", "Chandrashekhar Rao",
                 "కేసీఆర్", "కేసిఆర్", "చంద్రశేఖర్ రావు", "చంద్రశేఖర్‌రావు"]

# Headline words that suggest a timeline event. English is matched case-insensitively.
FLAG_WORDS = {
    "party_move": ["joins", "joined", "quits", "quit", "defects", "defected", "switches", "merger", "merges",
                   "expelled", "suspended from", "చేరారు", "చేరిక", "చేరనున్న", "గుడ్‌బై", "గుడ్ బై", "బహిష్కరణ"],
    "rename":     ["renamed", "rename", "bharat rashtra samithi", "పేరు మార్పు"],
    "office":     ["sworn in", "swearing-in", "takes oath", "oath", "chief minister", "ప్రమాణ స్వీకారం"],
    "resign":     ["resigns", "resigned", "resignation", "రాజీనామా"],
    "result":     ["wins", "won", "defeat", "defeated", "loses", "lost", "landslide", "results", "ఫలితాలు", "ఓటమి", "గెలుపు"],
    "legal":      ["arrest", "arrested", "cbi", "enforcement directorate", "chargesheet", "summons", "court", "అరెస్ట్", "నోటీసులు"],
    "alliance":   ["alliance", "tie-up", "pact", "పొత్తు"],
}
""")

code(r"""
import os, re, csv, json, time, random, urllib.request
from collections import Counter, defaultdict
try:
    from google.colab import drive
    drive.mount("/content/drive")
    BASE = DRIVE_DIR
except ImportError:
    BASE = os.path.abspath("political-intell-out")
OUT = os.path.join(BASE, PERSON)
P = lambda name: os.path.join(OUT, name)

BROAD = {"Chandrasekhar Rao", "Chandrashekhar Rao", "Kalvakuntla", "చంద్రశేఖర్ రావు", "చంద్రశేఖర్‌రావు"}

def rows_from_items():
    # Used when kcr_news.csv wasn't written: build the same rows from items.jsonl and decoded.jsonl.
    def jl(path):
        out = []
        if os.path.exists(path):
            for line in open(path, encoding="utf-8"):
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
        return out
    urls = {d["guid"]: d["url"] for d in jl(P("decoded.jsonl")) if d.get("url")}
    by = {}
    for it in jl(P("items.jsonl")):
        g = it.get("guid") or it.get("gnews_link")
        if not g or not it.get("date_ist"):
            continue
        r = by.setdefault(g, {"date_ist": it["date_ist"], "published_utc": it.get("published_utc") or "",
                              "title": it.get("title") or "", "source": it.get("source") or "",
                              "url": urls.get(g, ""), "gnews_link": it.get("gnews_link") or "", "_ed": set(), "_al": set()})
        r["_ed"].add(it.get("edition")); r["_al"].add(it.get("alias") or "")
    out = []
    for r in by.values():
        r["editions"] = "|".join(sorted(x for x in r.pop("_ed") if x))
        al = r.pop("_al")
        r["broad_only"] = "yes" if al and al <= BROAD else ""
        r["aliases_matched"] = "|".join(n for n in SPEAKER_NAMES if n.lower() in r["title"].lower())
        out.append(r)
    return out

if os.path.exists(P(f"{PERSON}_news.csv")):
    with open(P(f"{PERSON}_news.csv"), encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r["date_ist"]]
else:
    print(f"{PERSON}_news.csv not found; building the list from items.jsonl and decoded.jsonl")
    rows = rows_from_items()
rows.sort(key=lambda r: r["published_utc"])
print(len(rows), "articles from", rows[0]["date_ist"], "to", rows[-1]["date_ist"])
""")

code(r"""
# ---------- 1. Checks ----------
lines = []
say = lambda s="": (print(s), lines.append(s))
say(f"Articles: {len(rows)}")
dec = sum(1 for r in rows if r["url"])
say(f"Links decoded: {dec} ({100*dec/len(rows):.0f}%)")
say(f"Found only through broad aliases (check these): {sum(1 for r in rows if r['broad_only'])}")
say(f"No alias in the headline (Google matched the body): {sum(1 for r in rows if not r['aliases_matched'])}")
say()
say("Articles per year (en / te / both editions):")
per = defaultdict(Counter)
for r in rows:
    per[r["date_ist"][:4]][r["editions"]] += 1
for y in sorted(per):
    c = per[y]
    say(f"  {y}: {c.get('en',0):6d} / {c.get('te',0):6d} / {c.get('en|te',0):5d}")
say()
months = Counter(r["date_ist"][:7] for r in rows)
first, last = rows[0]["date_ist"][:7], rows[-1]["date_ist"][:7]
y, m = int(first[:4]), int(first[5:])
empty = []
while f"{y:04d}-{m:02d}" <= last:
    if months.get(f"{y:04d}-{m:02d}", 0) < 5:
        empty.append(f"{y:04d}-{m:02d} ({months.get(f'{y:04d}-{m:02d}', 0)})")
    y, m = (y + 1, 1) if m == 12 else (y, m + 1)
say(f"Months with fewer than 5 articles: {len(empty)}")
say("  " + ", ".join(empty[:60]))
say()
say("Top sources: " + ", ".join(f"{s} {n}" for s, n in Counter(r["source"] for r in rows).most_common(15)))
open(P("checks.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
""")

code(r"""
# ---------- 2. Daily timeline from headlines ----------
def tokens(t):
    return set(w for w in re.findall(r"\w+", t.lower()) if len(w) > 2)

def main_headlines(day_rows, k=3):
    # Pick headlines that many other headlines that day resemble (= the story most outlets ran).
    toks = [tokens(r["title"]) for r in day_rows]
    score = []
    for i, ti in enumerate(toks):
        s = sum(1 for j, tj in enumerate(toks) if i != j and ti and tj and len(ti & tj) / len(ti | tj) >= 0.25)
        score.append(s)
    order = sorted(range(len(day_rows)), key=lambda i: (-score[i], day_rows[i]["published_utc"]))
    picked, seen = [], []
    for i in order:
        if any(len(toks[i] & s) / max(1, len(toks[i] | s)) >= 0.4 for s in seen):
            continue
        picked.append(day_rows[i]); seen.append(toks[i])
        if len(picked) == k:
            break
    return picked

by_day = defaultdict(list)
for r in rows:
    by_day[r["date_ist"]].append(r)
with open(P(f"{PERSON}_days.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["date_ist", "articles", "sources", "telugu_articles", "headline_1", "headline_2", "headline_3", "url_1"])
    for d in sorted(by_day):
        rs = by_day[d]
        top = main_headlines(rs)
        hl = [f'{r["title"]} ({r["source"]})' for r in top] + ["", "", ""]
        w.writerow([d, len(rs), len({r["source"] for r in rs}), sum("te" in r["editions"] for r in rs),
                    hl[0], hl[1], hl[2], top[0]["url"] if top else ""])
busiest = sorted(by_day, key=lambda d: -len({r["source"] for r in by_day[d]}))[:15]
print("Busiest days by number of sources:")
for d in sorted(busiest):
    print(" ", d, len(by_day[d]), "|", main_headlines(by_day[d], 1)[0]["title"][:100])
""")

code(r"""
# ---------- 3. Candidate events from headlines ----------
def _pattern(word):
    # English words must match whole words ("merges" must not match "emerges"); Telugu matches as text.
    return re.compile(r"\b" + re.escape(word.lower()) + r"\b") if word.isascii() else re.compile(re.escape(word))
FLAG_PATTERNS = {kind: [_pattern(w) for w in words] for kind, words in FLAG_WORDS.items()}

def flags_for(title):
    t = title.lower()
    return [kind for kind, pats in FLAG_PATTERNS.items() if any(p.search(t) for p in pats)]

n = 0
with open(P(f"{PERSON}_flags.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["date_ist", "kinds", "title", "source", "editions", "url"])
    for r in rows:
        k = flags_for(r["title"])
        if k:
            w.writerow([r["date_ist"], "|".join(k), r["title"], r["source"], r["editions"], r["url"]]); n += 1
print(n, "candidate event headlines saved to", P(f"{PERSON}_flags.csv"))
pm = [r for r in rows if "party_move" in flags_for(r["title"])]
print(len(pm), "look like party moves; first few:")
for r in pm[:10]:
    print(" ", r["date_ist"], r["title"][:110])
""")

code(r"""
# ---------- 4. Small sample: download article text (resumable) ----------
import trafilatura
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

def load_jsonl(path):
    if not os.path.exists(path):
        return []
    out = []
    for line in open(path, encoding="utf-8"):
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return out

from googlenewsdecoder import gnewsdecoder

def ensure_url(r):
    # The collector may not have decoded every link yet; decode just the ones the sample needs.
    if not r["url"] and r["gnews_link"]:
        try:
            d = gnewsdecoder(r["gnews_link"], interval=2)
            if d.get("success", d.get("status")):
                r["url"] = d["decoded_url"]
        except Exception:
            pass
    return r

picked = []
by_month = defaultdict(list)
for d in by_day:
    by_month[d[:7]].append(d)
for mth, days in sorted(by_month.items()):
    for d in sorted(days, key=lambda d: -len({r["source"] for r in by_day[d]}))[:SAMPLE_DAYS_PER_MONTH]:
        rs = [r for r in map(ensure_url, main_headlines(by_day[d], ARTICLES_PER_DAY * 2)) if r["url"]][:ARTICLES_PER_DAY]
        picked += rs
done = {a["url"] for a in load_jsonl(P("articles_sample.jsonl"))}
todo = [r for r in picked if r["url"] not in done]
print(f"{len(picked)} articles in the sample, {len(todo)} still to download")
with open(P("articles_sample.jsonl"), "a", encoding="utf-8") as f:
    for i, r in enumerate(todo, 1):
        try:
            req = urllib.request.Request(r["url"], headers={"User-Agent": UA})
            html = urllib.request.urlopen(req, timeout=30).read()
            text, err = trafilatura.extract(html, favor_precision=True) or "", None
        except Exception as e:
            text, err = "", repr(e)[:200]
        f.write(json.dumps({**r, "text": text, "error": err}, ensure_ascii=False) + "\n"); f.flush()
        if i % 50 == 0:
            print(f"  {i}/{len(todo)}")
        time.sleep(FETCH_PAUSE + random.random())
arts = load_jsonl(P("articles_sample.jsonl"))
print(sum(1 for a in arts if len(a["text"]) > 300), "of", len(arts), "have usable text")
""")

code(r"""
# ---------- 5. Quotes from the sample ----------
QUOTE_RE = re.compile(r'[“"]([^”"]{%d,600})[”"]|‘([^’]{%d,600})’' % (MIN_QUOTE_CHARS, MIN_QUOTE_CHARS))
SAID_RE = re.compile(r"\b(said|says|told|alleged|asked|added|stated|remarked|వ్యాఖ్యానించారు|అన్నారు|పేర్కొన్నారు|ఆరోపించారు|తెలిపారు)\b", re.I)
SENT_RE = re.compile(r'(?<=[.!?।][”"’])\s+|(?<=[.!?।])\s+')
OTHER_SPEAKER_RE = re.compile(r"([A-Z][a-z]+(?:\s+[A-Z][a-z.]+){0,3})\s+(?:said|says|told|alleged|added|asked)\b")

def has_kcr(text):
    return any(n.lower() in text.lower() for n in SPEAKER_NAMES)

def speaker_guess(sentence, m, prev):
    # Look only at the words around the quote, never inside it ("KCR family looted ..." is not KCR speaking).
    before, after = sentence[max(0, m.start() - 90):m.start()], sentence[m.end():m.end() + 60]
    other = [o for o in OTHER_SPEAKER_RE.findall(before) if o.split()[0] not in ("He", "She", "They", "It", "The")]
    if other and not has_kcr(other[-1]):
        return "", f"other speaker: {other[-1]}"
    if has_kcr(before) or has_kcr(after):
        return "KCR", "named next to the quote"
    if re.match(r"\s*(He|The chief minister|The CM|The BRS chief|The TRS chief)\b", sentence) and has_kcr(prev):
        return "KCR?", "pronoun after KCR"
    return "", "unclear"

qrows = []
for a in arts:
    sents = SENT_RE.split(a["text"] or "")
    for i, s in enumerate(sents):
        for m in QUOTE_RE.finditer(s):
            q = (m.group(1) or m.group(2)).strip()
            who, why = speaker_guess(s, m, sents[i - 1] if i else "")
            qrows.append({"date_ist": a["date_ist"], "speaker_guess": who, "how": why,
                          "has_said_verb": bool(SAID_RE.search(s)), "quote": q,
                          "lang": "te" if re.search(r"[\u0C00-\u0C7F]", q) else "en",
                          "sentence": s[:600], "source": a["source"], "url": a["url"]})
with open(P(f"{PERSON}_quotes.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(qrows[0].keys()) if qrows else ["quote"])
    w.writeheader(); w.writerows(qrows)
print(len(qrows), "quoted passages;", sum(q["speaker_guess"] == "KCR" for q in qrows), "named KCR next to the quote")
for q in [q for q in qrows if q["speaker_guess"] == "KCR"][:8]:
    print(" ", q["date_ist"], q["lang"], "|", q["quote"][:120])
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "name": "python3"},
      "language_info": {"name": "python"}, "colab": {"provenance": []}}, "nbformat": 4, "nbformat_minor": 0}
json.dump(nb, open("kcr_timeline.ipynb", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote kcr_timeline.ipynb with", len(cells), "cells")
