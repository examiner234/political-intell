# Telugu YouTube transcript helpers (yt-dlp, no official API). Pasted into cell 1 of youtube_telugu_transcripts.ipynb.
import json, re, time, html
import yt_dlp

COOKIES_FILE = None   # e.g. "/content/drive/MyDrive/political-intell/youtube_cookies.txt" if YouTube says "not a bot"

def _ydl():
    opts = {"skip_download": True, "quiet": True, "no_warnings": True, "extractor_retries": 3,
            "js_runtimes": {"deno": {}, "node": {}}}   # Colab has node; newer YouTube pages need a JS runtime
    if COOKIES_FILE:
        opts["cookiefile"] = COOKIES_FILE
    return yt_dlp.YoutubeDL(opts)

def pick_track(info):
    """Telugu CC (uploaded) first, else Telugu auto-captions of a Telugu video. Returns (source, lang_key, formats)."""
    subs = info.get("subtitles") or {}
    for k in subs:
        if k == "te" or k.startswith("te-"):
            return "te_cc", k, subs[k]
    auto = info.get("automatic_captions") or {}
    if "te-orig" in auto:            # yt-dlp marks the video's own spoken language with -orig
        return "te_auto", "te-orig", auto["te-orig"]
    return "none", None, []          # plain auto "te" without -orig is a machine translation; skipped

def parse_json3(text):
    rows = []
    for e in json.loads(text).get("events", []):
        segs = e.get("segs")
        if not segs or "tStartMs" not in e:
            continue
        t = "".join(s.get("utf8", "") for s in segs).replace("\n", " ").strip()
        if not t:
            continue
        start = e["tStartMs"] / 1000
        rows.append({"start": round(start, 3), "end": round(start + e.get("dDurationMs", 0) / 1000, 3), "text": t})
    return rows

def _ts(s):
    p = s.strip().replace(",", ".").split(":")
    return round(sum(float(x) * 60 ** i for i, x in enumerate(reversed(p))), 3)

def parse_vtt(text):
    rows, last = [], None
    for block in re.split(r"\n\s*\n", text.replace("\r", "")):
        lines = block.strip().split("\n")
        i = next((j for j, l in enumerate(lines) if "-->" in l), None)
        if i is None:
            continue
        a, b = lines[i].split("-->")
        t = " ".join(re.sub(r"<[^>]+>", "", l) for l in lines[i + 1:]).strip()
        t = html.unescape(t)
        if t and t != last:
            rows.append({"start": _ts(a), "end": _ts(b.split()[0]), "text": t})
            last = t
    return rows

def _fetch(ydl, url, tries=5):
    for n in range(tries):
        try:
            return ydl.urlopen(url).read().decode("utf-8")
        except Exception as e:   # yt-dlp's HTTPError has .status, urllib's has .code
            code = getattr(e, "status", None) or getattr(e, "code", None)
            if code == 429 and n < tries - 1:
                wait = 30 * (n + 1)
                print(f"  YouTube says too many requests (429), waiting {wait}s")
                time.sleep(wait)
            else:
                raise

def get_transcript(url):
    """Returns (meta dict, rows list). rows = [{start, end, text}]. Downloads no video."""
    with _ydl() as ydl:
        info = ydl.extract_info(url, download=False)
        source, lang, fmts = pick_track(info)
        meta = {"video_id": info.get("id"), "title": info.get("title"), "channel": info.get("channel"),
                "upload_date": info.get("upload_date"), "duration": info.get("duration"),
                "source": source, "lang_key": lang,
                "cc_langs": " ".join(sorted((info.get("subtitles") or {}).keys())),
                "auto_orig": " ".join(k for k in (info.get("automatic_captions") or {}) if k.endswith("-orig"))}
        rows = []
        by_ext = {f.get("ext"): f.get("url") for f in fmts}
        if "json3" in by_ext:
            rows = parse_json3(_fetch(ydl, by_ext["json3"]))
        elif "vtt" in by_ext:
            rows = parse_vtt(_fetch(ydl, by_ext["vtt"]))
        return meta, rows
