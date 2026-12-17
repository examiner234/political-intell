"""Feasibility run: dated Google News feeds -> decoded article URLs -> article text.

Usage:
  python3 run_test.py feeds   --out OUT     # step 1: pull feeds, write feeds.jsonl + counts.tsv
  python3 run_test.py decode  --out OUT     # step 2: decode Google News links (googlenewsdecoder)
  python3 run_test.py fetch   --out OUT --sample 40   # step 3: fetch + extract article text
Each step resumes from what is already in OUT. Throttled on purpose.
"""
import argparse
import csv
import json
import os
import random
import re
import time

from gnews import feed_url, http_get, parse_feed

HERE = os.path.dirname(os.path.abspath(__file__))


def read_tsv(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def load_jsonl(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def step_feeds(out, pause):
    leaders, windows = read_tsv("leaders.tsv"), read_tsv("windows.tsv")
    path = os.path.join(out, "feeds.jsonl")
    done = {(r["leader"], r["window"], r["lang"]) for r in load_jsonl(os.path.join(out, "queries.jsonl"))}
    with open(path, "a", encoding="utf-8") as fi, open(os.path.join(out, "queries.jsonl"), "a", encoding="utf-8") as fq:
        for w in windows:
            for l in leaders:
                for lang in ("en", "te"):
                    if (l["key"], w["label"], lang) in done:
                        continue
                    q = l["en_query"] if lang == "en" else l["te_query"]
                    url = feed_url(q, w["after"], w["before"], lang)
                    rec = {"leader": l["key"], "window": w["label"], "lang": lang, "url": url}
                    try:
                        items = parse_feed(http_get(url))
                        rec.update(n_items=len(items), error=None)
                    except Exception as e:  # noqa: BLE001
                        items, rec = [], {**rec, "n_items": 0, "error": repr(e)[:300]}
                    for it in items:
                        it.update(leader=l["key"], window=w["label"], lang=lang)
                        fi.write(json.dumps(it, ensure_ascii=False) + "\n")
                    fq.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    fq.flush(); fi.flush()
                    print(rec["leader"], rec["window"], lang, rec["n_items"], rec["error"] or "")
                    time.sleep(pause + random.random())
    # counts table
    qs = load_jsonl(os.path.join(out, "queries.jsonl"))
    with open(os.path.join(out, "counts.tsv"), "w", encoding="utf-8") as f:
        f.write("window\tleader\ten\tte\n")
        for w in windows:
            for l in leaders:
                c = {r["lang"]: r["n_items"] for r in qs if r["window"] == w["label"] and r["leader"] == l["key"]}
                f.write(f"{w['label']}\t{l['key']}\t{c.get('en', '')}\t{c.get('te', '')}\n")


def decode_one(url, interval):
    try:
        from googlenewsdecoder import gnewsdecoder
    except ImportError:  # older package versions
        from googlenewsdecoder import new_decoderv1 as gnewsdecoder
    r = gnewsdecoder(url, interval=interval)
    ok = r.get("success", r.get("status"))
    return (r.get("decoded_url") if ok else None), (r.get("message") or r.get("error"))


def step_decode(out, interval, limit):
    items = load_jsonl(os.path.join(out, "feeds.jsonl"))
    path = os.path.join(out, "decoded.jsonl")
    done = {r["gnews_link"] for r in load_jsonl(path)}
    todo = []
    seen = set(done)
    for it in items:
        if it["gnews_link"] and it["gnews_link"] not in seen:
            seen.add(it["gnews_link"]); todo.append(it)
    random.seed(7)
    random.shuffle(todo)
    if limit:
        todo = todo[:limit]
    ok = fail = 0
    with open(path, "a", encoding="utf-8") as f:
        for it in todo:
            t0 = time.time()
            try:
                real, msg = decode_one(it["gnews_link"], interval)
            except Exception as e:  # noqa: BLE001
                real, msg = None, repr(e)[:300]
            ok += bool(real); fail += not real
            f.write(json.dumps({"gnews_link": it["gnews_link"], "url": real, "error": msg if not real else None,
                                "secs": round(time.time() - t0, 2)}, ensure_ascii=False) + "\n")
            f.flush()
            print(f"ok={ok} fail={fail}", (real or msg or "")[:100])


def extract_text(html):
    try:
        import trafilatura
        return trafilatura.extract(html, include_comments=False, favor_precision=True) or ""
    except ImportError:
        paras = re.findall(r"<p[^>]*>(.*?)</p>", html.decode("utf-8", "ignore") if isinstance(html, bytes) else html, re.S)
        return "\n".join(re.sub(r"<[^>]+>", "", p).strip() for p in paras if p.strip())


def step_fetch(out, sample, pause):
    feeds = {it["gnews_link"]: it for it in load_jsonl(os.path.join(out, "feeds.jsonl"))}
    dec = [d for d in load_jsonl(os.path.join(out, "decoded.jsonl")) if d["url"]]
    path = os.path.join(out, "articles.jsonl")
    done = {a["url"] for a in load_jsonl(path)}
    # spread the sample across leader x lang
    buckets = {}
    for d in dec:
        meta = feeds.get(d["gnews_link"], {})
        buckets.setdefault((meta.get("leader"), meta.get("lang")), []).append((d, meta))
    picks = []
    while len(picks) < sample and any(buckets.values()):
        for k in list(buckets):
            if buckets[k] and len(picks) < sample:
                picks.append(buckets[k].pop(0))
    with open(path, "a", encoding="utf-8") as f:
        for d, meta in picks:
            if d["url"] in done:
                continue
            try:
                html = http_get(d["url"])
                text, err = extract_text(html), None
            except Exception as e:  # noqa: BLE001
                text, err = "", repr(e)[:300]
            f.write(json.dumps({**meta, "url": d["url"], "text": text, "chars": len(text), "error": err},
                               ensure_ascii=False) + "\n")
            f.flush()
            print(meta.get("leader"), meta.get("lang"), len(text), err or "")
            time.sleep(pause)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["feeds", "decode", "fetch"])
    ap.add_argument("--out", default="out")
    ap.add_argument("--pause", type=float, default=3.0, help="seconds between feed/article requests")
    ap.add_argument("--interval", type=float, default=2.0, help="decoder seconds between calls")
    ap.add_argument("--limit", type=int, default=150, help="max links to decode (0 = all)")
    ap.add_argument("--sample", type=int, default=40, help="articles to fetch")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    {"feeds": lambda: step_feeds(a.out, a.pause),
     "decode": lambda: step_decode(a.out, a.interval, a.limit),
     "fetch": lambda: step_fetch(a.out, a.sample, a.pause)}[a.step]()
