"""Builds youtube_telugu_transcripts.ipynb from yt_te_core.py. Run: python3 build_youtube_te_nb.py"""
import json, os
here = os.path.dirname(os.path.abspath(__file__))
core = open(os.path.join(here, "yt_te_core.py"), encoding="utf-8").read().split("\n", 1)[1]  # drop header comment
cells = []
def md(s): cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})
def code(s): cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})

md(r"""
# Telugu YouTube transcripts with timings (yt-dlp, no YouTube API)

For each video: if it has **Telugu CC** (subtitles the channel uploaded), take those. If not, take **Telugu
auto-captions** (only when Telugu is the video's own spoken language, not a machine translation). No video is downloaded.
Each caption line is saved with its start and end second.

1. Run cell 1: it tests one video and prints the first lines.
2. Put your video links in cell 2 and run it. One CSV per video lands in `MyDrive/political-intell/youtube_transcripts/`,
   plus `index.csv` with one row per video (including videos with no Telugu). Videos already saved are skipped.

**If YouTube says "Sign in to confirm you're not a bot":** Colab's address is blocked for a while. Either try again later,
or export a cookies file from your own browser while signed in to YouTube (a "Get cookies.txt LOCALLY" type extension),
save it to Drive as `political-intell/youtube_cookies.txt`, and set `COOKIES_FILE` in cell 1 to that path.
Never put your password anywhere here.
""")

code(r"""
# Cell 1: one-video test
!pip -q install -U "yt-dlp[default]"
""" + core + r"""

TEST_URL = "https://www.youtube.com/watch?v=PUT_VIDEO_ID_HERE"   # any Telugu news or speech video
meta, rows = get_transcript(TEST_URL)
print(meta)
print(len(rows), "lines")
for r in rows[:10]:
    print(f"{r['start']:8.1f} - {r['end']:8.1f}  {r['text']}")
""")

code(r"""
# Cell 2: a list of videos, saved to Drive (skips videos already done; errors are retried next run)
import csv, os, re, time
from google.colab import drive
drive.mount("/content/drive")
OUT = "/content/drive/MyDrive/political-intell/youtube_transcripts"
os.makedirs(OUT, exist_ok=True)

URLS = '''
https://www.youtube.com/watch?v=PUT_VIDEO_ID_HERE
'''.split()
PAUSE = 5   # seconds between videos

INDEX = f"{OUT}/index.csv"
COLS = ["video_id", "title", "channel", "upload_date", "duration", "source", "lang_key", "cc_langs", "auto_orig", "lines", "error"]
done = set()
if os.path.exists(INDEX):
    with open(INDEX, encoding="utf-8-sig") as f:
        done = {r["video_id"] for r in csv.DictReader(f) if r["source"] != "error"}

def vid_of(u):
    m = re.search(r"(?:v=|youtu\.be/|shorts/|live/|embed/)([\w-]{11})", u)
    return m.group(1) if m else u

def log(row):
    new = not os.path.exists(INDEX)
    with open(INDEX, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        if new: w.writeheader()
        w.writerow({k: row.get(k, "") for k in COLS})

for i, u in enumerate(URLS, 1):
    vid = vid_of(u)
    if vid in done:
        continue
    try:
        meta, rows = get_transcript(u)
    except Exception as e:
        msg = str(e)
        log({"video_id": vid, "source": "error", "error": msg[:300]})
        print(i, vid, "ERROR", msg[:200])
        if "not a bot" in msg or "Sign in" in msg:
            print("YouTube is blocking Colab right now. See the note at the top (cookies file or try later).")
            break
        continue
    if rows:
        with open(f"{OUT}/{meta['video_id']}.csv", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=["video_id", "source", "start", "end", "text"])
            w.writeheader()
            for r in rows:
                w.writerow({"video_id": meta["video_id"], "source": meta["source"], **r})
    log({**meta, "lines": len(rows)})
    done.add(meta["video_id"])
    print(i, meta["video_id"], meta["source"], len(rows), "lines", (meta["title"] or "")[:60])
    time.sleep(PAUSE)
print("finished")
""")

nb = {"cells": cells, "metadata": {"colab": {"provenance": []}, "kernelspec": {"name": "python3", "display_name": "Python 3"},
      "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 0}
json.dump(nb, open(os.path.join(here, "youtube_telugu_transcripts.ipynb"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("written")
