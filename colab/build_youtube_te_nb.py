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
2. Cells 2 and 3 find videos by searching leaders week by week (see below). Cell 4 gets their transcripts; you can also give it video or channel links yourself. One CSV per video lands in `MyDrive/political-intell/youtube_transcripts/`,
   plus `index.csv` (one row per finished video, including ones with no Telugu) and `failed.csv` (videos to retry later).
   It goes slowly with pauses on purpose. If Colab stops, run cell 1 and the cell you were on again: it carries on where it stopped.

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

md(r"""
## Find videos by leader, week by week
Cell 2 tests one leader for one week. Cell 3 searches every leader in `leaders.csv` (Drive) for each week, newest week first,
about 2 years back, and adds the videos to the queue. Cell 4 then gets the transcripts. You can stop cell 3 any time and run cell 4.
""")
code(open(os.path.join(here, "yt_te_leaders_test.py"), encoding="utf-8").read())
code(open(os.path.join(here, "yt_te_leaders_run.py"), encoding="utf-8").read())
code(open(os.path.join(here, "yt_te_cell2.py"), encoding="utf-8").read())

nb = {"cells": cells, "metadata": {"colab": {"provenance": []}, "kernelspec": {"name": "python3", "display_name": "Python 3"},
      "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 0}
json.dump(nb, open(os.path.join(here, "youtube_telugu_transcripts.ipynb"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("written")
