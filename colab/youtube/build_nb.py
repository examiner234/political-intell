"""Builds youtube_daily.ipynb from yt_core.py. Run: python3 build_nb.py"""
import json, os
here = os.path.dirname(os.path.abspath(__file__))
cells = []
def md(s): cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})
def code(s): cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})

md(r"""
# YouTube channels: new uploads every day (YouTube Data API, free quota)

Pulls every new upload from the Telugu news, party and leader channels in your list, with title, date, description,
views, likes, comment count and video ID, into your Google Drive. Run it once a day. It never repeats a video, and if
it stops halfway it carries on next time.

**Cost:** free. It reads each channel's uploads list (1 unit per 50 videos) and then the video details
(1 unit per 50 videos). It never uses search, which has its own small limit. 35 channels take roughly 100 to 300 units a
day out of the free 10,000. It stops itself at `DAILY_BUDGET` units.

**Your API key (one time, about 5 minutes):**
1. Open https://console.cloud.google.com/ and sign in with your Google account.
2. Top bar > project picker > **New project**, name it `political-intell`, **Create**, then select it.
3. Search bar: **YouTube Data API v3** > **Enable**.
4. Left menu **APIs & Services > Credentials** > **Create credentials > API key**. Copy the key.
5. Click the new key > **API restrictions > Restrict key** > tick only **YouTube Data API v3** > **Save**.
6. In this notebook, click the key icon (**Secrets**) in the left bar, **Add new secret**, name `YOUTUBE_API_KEY`,
   paste the key as the value, and turn on **Notebook access**. The key stays in your Colab account, not in Drive or GitHub.
   (If you skip this, the notebook asks for the key each time in a hidden box.)

No billing account or card is needed for this API.

**How to run:** Runtime > Run all, and allow Google Drive when it asks.

**Where results land:** `MyDrive/political-intell/youtube/`
- `channels.csv`: your channel list. Add or remove rows here; `ref` can be a channel ID (`UC...`), a handle (`@name`)
  or an old username (`user:name`). Names it can't find are printed in red text in the run log.
- `videos.csv`: one row per video, newest runs appended at the bottom. Views, likes and comments are as of `stats_at_utc`.
- `state.json` and `runs.jsonl`: what has been done, and units used per day.

The first run takes the latest 100 videos per channel. After that, each run takes everything new since the last run.
""")

code(r"""
# ---------- Settings (edit these) ----------
DRIVE_DIR = "/content/drive/MyDrive/political-intell/youtube"
DAILY_BUDGET = 9000        # stop at this many units per day (Google's free limit is 10,000; resets midnight Pacific, about 1:30 PM IST)
FIRST_RUN_PAGES = 2        # first run per channel: 2 pages x 50 = latest 100 videos
MAX_PAGES = 20             # later runs: at most 1,000 new videos per channel per run
CHANNELS_URL = "https://raw.githubusercontent.com/examiner234/political-intell/claude/project-thread-j8m1kn/colab/youtube/channels.csv"
REFRESH_LIST_FROM_GITHUB = False   # True = replace your Drive channels.csv with the GitHub list
""")

core = open(os.path.join(here, "yt_core.py"), encoding="utf-8").read()
code("%%writefile /content/yt_core.py\n" + core)

code(r"""
import os, sys, getpass, urllib.request, requests, importlib
from google.colab import drive
drive.mount("/content/drive")
os.makedirs(DRIVE_DIR, exist_ok=True)

# API key: Colab Secrets first, else a hidden box. Never written to Drive.
try:
    from google.colab import userdata
    KEY = userdata.get("YOUTUBE_API_KEY")
except Exception:
    KEY = None
if not KEY:
    KEY = getpass.getpass("Paste your YouTube API key (hidden): ").strip()

# Channel list: your Drive copy, or the starter list from GitHub the first time
list_path = os.path.join(DRIVE_DIR, "channels.csv")
if REFRESH_LIST_FROM_GITHUB or not os.path.exists(list_path):
    urllib.request.urlretrieve(CHANNELS_URL, list_path)
    print("Saved the starter channel list to", list_path)

sys.path.insert(0, "/content")
import yt_core; importlib.reload(yt_core)

session = requests.Session()
def http_get(url, params):
    r = session.get(url, params=params, timeout=30)
    try:
        return r.status_code, r.json()
    except Exception:
        return r.status_code, {"error": {"message": r.text[:300]}}

def log(msg):
    print(("\033[91m" + msg + "\033[0m") if "NOT FOUND" in msg else msg)

rows = yt_core.read_channels(list_path)
print(f"{len(rows)} channels in your list. Collecting...")
col = yt_core.Collector(KEY, DRIVE_DIR, http_get, daily_budget=DAILY_BUDGET,
                        first_run_pages=FIRST_RUN_PAGES, max_pages=MAX_PAGES, log=log)
summary = col.run(rows)
print()
print(f"New videos this run: {summary['new_videos']} from {summary['channels']} channels")
print(f"Units used this run: {summary['units_this_run']}; today so far: {summary['units_today_pt']} of {DAILY_BUDGET}")
""")

code(r"""
# Newest videos collected (look only; nothing changes)
import pandas as pd
vp = os.path.join(DRIVE_DIR, "videos.csv")
v = pd.read_csv(vp, dtype=str) if os.path.exists(vp) else pd.DataFrame(columns=yt_core.FIELDS)
print(len(v), "videos in videos.csv")
v.sort_values("published_utc", ascending=False)[["published_ist", "channel_title", "title", "view_count", "url"]].head(25)
""")

code(r"""
# Videos per channel per day (last 7 days, IST)
v["day"] = v["published_ist"].str[:10]
pd.crosstab(v["channel_title"], v["day"]).iloc[:, -7:]
""")

nb = {"cells": cells, "metadata": {"colab": {"provenance": []}, "kernelspec": {"display_name": "Python 3", "name": "python3"},
      "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 0}
for c in nb["cells"]:
    c["source"] = c["source"].splitlines(keepends=True)
json.dump(nb, open(os.path.join(here, "youtube_daily.ipynb"), "w"), indent=1, ensure_ascii=False)
print("wrote youtube_daily.ipynb")
