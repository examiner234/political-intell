# political-intell

Chronological news record for Andhra Pradesh and Telangana politics: who did or said what, where, and when.

## gnews_test/ — feasibility test (Google News RSS + googlenewsdecoder)

Tests whether dated Google News search feeds, decoded with
[googlenewsdecoder](https://github.com/SSujitX/google-news-url-decoder), can feed a
person / place / time database. Test leaders: KCR, Chandrababu Naidu, Y. S. Jagan Mohan Reddy, G. Kishan Reddy.
`person_id` in `leaders.tsv` links to the project's `people.tsv` / `contests.tsv`.

```
pip install -r gnews_test/requirements.txt
cd gnews_test
python3 test_parse.py                      # offline parser check
python3 run_test.py feeds  --out out       # 4 leaders x 10 windows x en/te = 80 feed queries
python3 run_test.py decode --out out       # decode up to 150 links, logs success rate
python3 run_test.py fetch  --out out --sample 40
```

Needs network access to news.google.com (feeds and decoding), pypi.org (install) and the
publisher sites (article text), so the environment's network access must be Full.

Status (2026-12-16): code written, parser checked offline. Not yet run against Google News:
the session's network does not reach news.google.com or pypi.org yet.

### Record format (filled from article text)

`events.jsonl`
| field | meaning |
|---|---|
| person_id, person | who (from people.tsv where matched) |
| action | what happened, short verb phrase |
| place | where it happened (district / city / constituency) |
| event_date | when it happened, as the article states it; may differ from published |
| published | feed pubDate |
| source, url | publisher and decoded article URL |

`quotes.jsonl`: speaker, quote (only text inside quotation marks in the article, original language),
lang, context, event_date, published, url.

`party_changes.jsonl`: person, from_party, to_party, date, evidence sentence, url,
check (matches / not in / contradicts contests.tsv).

### Known limits of contests.tsv as the party-switch check
- TRS and BRS are stored as one label, "BRS (TRS)", so the 2022 rename is not visible there.
- No 2009 Lok Sabha data, so Jagan's Congress years (Kadapa MP) are missing; the 2010-11 switch
  to YSRCP has to come from news.

## colab/kcr_google_news.ipynb — KCR news collector, 2014 to today

[Open in Colab](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-6wydj1/colab/kcr_google_news.ipynb).
Searches each English and Telugu alias separately in the English and Telugu editions, splits date windows
that hit the ~100-item cap, decodes links, dedupes, and saves `kcr_news.csv` / `.jsonl` to Google Drive.
Resumable. `build_nb.py` regenerates the notebook.

## colab/kcr_timeline.ipynb — step 2, run after the collector

[Open in Colab](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-6wydj1/colab/kcr_timeline.ipynb).
Reads `kcr_news.csv`: completeness checks, a one-row-per-day headline timeline, candidate events from headlines
(party moves, renames, swearing-in, results, legal), and a small sample of article text with quoted passages and a
speaker guess. Needs only the links it samples to be decoded. `build_timeline_nb.py` regenerates it.

Findings from testing (Dec 2026): a 7-term OR query made Google ignore `after:`/`before:` (0 of 1,800 items
in range), so aliases are searched one at a time; per-alias searches also found more articles than one OR
search (48 vs 37 for one day). Exact-phrase searches for full names often return about 10 items per window.
Google answered 429 once in 26 requests at a 2-3 s pace; the notebook waits and retries.

## colab/kcr_articles.ipynb — article text for every collected link

[Open in Colab](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-6wydj1/colab/kcr_articles.ipynb).
Dedupes `items.jsonl`, decodes Google News links 8 at a time (a short test at 16 at once decoded 120 of 120 with no
refusals; it pauses 5 minutes if over half of the last 60 fail), then downloads articles with 30 threads and at most
3 at a time per site, and extracts title, date, text, main image link and inline image links with trafilatura.
Saves 1,000 articles per file in `kcr/articles/`, resumable. `short_text` marks texts under 400 characters for a
later Playwright retry. `build_articles_nb.py` regenerates it.

## Hour windows on past dates (tested 2026-12-20, query "Telangana", 5 days from 2023 to 2026)
- `after:`/`before:` with epoch seconds, ISO times or "date time" returned 0 items on every day.
- `when:2h` / `when:1d` ignore `before:` and return the last 2 hours / last day counted from now.
- So past dates can't be sliced below one day. A full-day "Telangana" search returned 46 to 77 items, under the 100 cap,
  yet district and topic searches for the same day found about 3.5 times as many unique items
  (240 vs 71 on 2024-06-04; 271 vs 72 on 2025-03-12). Many narrow searches return about 10 items.
Scripts: `gnews_test/hour_window_test.py`, `gnews_test/split_test.py`.

## colab/telangana_news.ipynb — Telangana news by place, day by day

[Open in Colab](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-6wydj1/colab/telangana_news.ipynb).
24 searches per day (Telangana, Hyderabad, 10 districts, 5 topics in English; 7 places in Telugu), newest day first by
default, decoding links while gathering. Saves monthly files under `MyDrive/political-intell/news/items/`, resumes by day.
Tested on 2025-03-11 and 2025-03-12: 275 and 273 found, 412 of 425 new articles decoded, 2-3 minutes a day.

## colab/andhrajyothy_sitemaps.ipynb — Andhra Jyothy, every day's stories from today backwards

[Open in Colab](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-6ac8ey/colab/andhrajyothy_sitemaps.ipynb).
Reads the site's daily sitemap (`/sitemaps/post-sitemap-YYYY/post-sitemap-YYYY-MM-DD.xml`), changing only the date,
newest day first. Sorts each address into state (andhra-pradesh / telangana), undivided district folder, section
(national, politics, elections, editorial, videos ...), with hints for newer districts and mandals from the English
title words, and keeps each story's photo addresses and Telugu captions. Optional steps: WordPress API (if open from
India), article pages (Telugu headline, published time, dateline place, full text, YouTube ids), video sitemaps.
Saves to `MyDrive/political-intell/andhrajyothy/`, resumable. Address rules are in `aj_core.py`
(checked by `test_aj_core.py`); `build_andhrajyothy_nb.py` regenerates the notebook.
`data/mandals_ap_tg.csv` is the AP + Telangana mandal list used for mandal hints; `data/people_ap_tg.tsv`
(from politicians/out/people.tsv) feeds the `leaders` column: politicians named in each photo's Telugu caption or
the English title words, matched by consonant skeleton. Step 7 writes `leader_photos.csv`, photo addresses whose
caption names exactly one leader (a label list for face recognition later; no photos are downloaded).
