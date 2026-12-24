# Cell 4: transcripts for the queue (from cell 3, or your own video/channel links). Slow and steady, resumes after a restart, failed videos go to failed.csv and are retried later.
import csv, os, re, time, random
from google.colab import drive
drive.mount("/content/drive")
OUT = "/content/drive/MyDrive/political-intell/youtube_transcripts"
os.makedirs(OUT, exist_ok=True)

# Leave empty to use the queue from cell 3. Or add video links and/or channel links (e.g. https://www.youtube.com/@etvandhrapradesh); channels come newest first.
SOURCES = """

""".split()
MAX_PER_CHANNEL = None      # e.g. 2000 to take only each channel's newest 2000 videos
REFRESH_QUEUE = False       # True = list the channels again (new uploads); False = reuse the saved queue
PAUSE = (6, 12)             # random seconds between videos
MAX_TRIES = 5               # a failed video is retried on later runs up to this many times
BLOCK_WAIT = 15 * 60        # if YouTube says "not a bot": wait this long, try again; 3 blocks in a row = stop

INDEX, FAILED, QUEUE = f"{OUT}/index.csv", f"{OUT}/failed.csv", f"{OUT}/queue.txt"
COLS = ["video_id", "title", "channel", "upload_date", "duration", "source", "lang_key", "cc_langs", "auto_orig", "lines", "error"]   # "error" kept for files from the first version

def vid_of(u):
    m = re.search(r"(?:v=|youtu\.be/|shorts/|live/|embed/)([\w-]{11})", u)
    return m.group(1) if m else None

def list_channel(u):
    u = u.rstrip("/")
    if ("/@" in u or "/channel/" in u or "/c/" in u) and not u.endswith(("/videos", "/streams", "/shorts")):
        u += "/videos"
    opts = {"extract_flat": "in_playlist", "quiet": True, "no_warnings": True, "playlistend": MAX_PER_CHANNEL}
    if COOKIES_FILE: opts["cookiefile"] = COOKIES_FILE
    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info(u, download=False)
    return [e["id"] for e in info.get("entries") or [] if e.get("id")]

# 1. Queue (saved to Drive so a restart does not list channels again). Channels take turns, so each one's newest come first.
if os.path.exists(QUEUE) and not REFRESH_QUEUE:
    queue = open(QUEUE).read().split()
else:
    singles, chans = [], []
    for u in SOURCES:
        v = vid_of(u)
        if v:
            singles.append(v)
        else:
            ids = list_channel(u); chans.append(ids); print("listed", len(ids), "videos from", u)
    queue = singles + [ids[i] for i in range(max(map(len, chans), default=0)) for ids in chans if i < len(ids)]
    old = open(QUEUE).read().split() if os.path.exists(QUEUE) else []
    queue = list(dict.fromkeys(queue + old))
    open(QUEUE, "w").write("\n".join(queue))

# 2. What is done and what failed
done = set()
if os.path.exists(INDEX):
    with open(INDEX, encoding="utf-8-sig") as f:
        done = {r["video_id"] for r in csv.DictReader(f) if r.get("source") != "error"}
failed = {}
if os.path.exists(FAILED):
    with open(FAILED, encoding="utf-8-sig") as f:
        failed = {r["video_id"]: r for r in csv.DictReader(f)}

def save_failed():
    with open(FAILED, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["video_id", "tries", "last_try", "error"]); w.writeheader()
        w.writerows(failed.values())

def log(meta):
    new = not os.path.exists(INDEX)
    with open(INDEX, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        if new: w.writeheader()
        w.writerow({k: meta.get(k, "") for k in COLS})

# New videos first (in queue order), then earlier failures
todo = [v for v in queue if v not in done and v not in failed]
todo += [v for v, r in failed.items() if v not in done and int(r["tries"]) < MAX_TRIES]
print(f"{len(done)} done, {len(failed)} in failed.csv, {len(todo)} to try now")

n_ok = n_none = n_fail = blocks = errs = 0
stopped = False
t0 = time.time()
i = 0
while i < len(todo):
    vid = todo[i]
    try:
        meta, rows = get_transcript(f"https://www.youtube.com/watch?v={vid}")
    except Exception as e:
        msg = str(e)
        if "not a bot" in msg or "Sign in to confirm" in msg:
            blocks += 1
            if blocks >= 3:
                print("\nYouTube blocked 3 times in a row. Stopping; run this cell again later (or add a cookies file, see top).")
                stopped = True
                break
            print(f"\nYouTube says 'not a bot'. Waiting {BLOCK_WAIT // 60} min, then trying the same video again.")
            time.sleep(BLOCK_WAIT)
            continue
        blocks = 0; errs += 1; n_fail += 1
        r = failed.get(vid, {"tries": 0})
        failed[vid] = {"video_id": vid, "tries": int(r["tries"]) + 1, "last_try": time.strftime("%Y-%m-%d %H:%M"), "error": msg[:200]}
        save_failed()
        time.sleep(min(30 * errs, 600))   # wait longer after each error in a row
        i += 1
        continue
    blocks = errs = 0
    if rows:
        with open(f"{OUT}/{meta['video_id']}.csv", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=["video_id", "source", "start", "end", "text"]); w.writeheader()
            for r in rows:
                w.writerow({"video_id": meta["video_id"], "source": meta["source"], **r})
        n_ok += 1
    else:
        n_none += 1
    log({**meta, "lines": len(rows)}); done.add(vid)
    if failed.pop(vid, None):
        save_failed()
    i += 1
    rate = i / max(time.time() - t0, 1) * 3600
    print(f"\r{i}/{len(todo)}  saved {n_ok}  no Telugu {n_none}  failed {n_fail}  ~{rate:.0f}/hour  last: {vid} {meta['source']}   ", end="")
    time.sleep(random.uniform(*PAUSE))
if not stopped:
    print("\nFinished this run. Run it again any time: it carries on where it stopped.")
