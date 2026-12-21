# All Colab notebooks in one place

Every political-intell Colab notebook, gathered from the separate `claude/project-thread-*` branches on 21 Dec 2026.
The small helper files they download (code, boundary files, lists) sit next to them, and the download addresses
inside the notebooks now point to this folder, so each notebook works on its own from here.
The original branches are untouched.

Click a name to open it in Colab.

## News
| Notebook | What it does |
|---|---|
| [kcr_google_news](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-wfcvdc/notebooks/news/kcr_google_news.ipynb) | Collects every Google News item about KCR, 2014 to today, English and Telugu, to Drive |
| [kcr_articles](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-wfcvdc/notebooks/news/kcr_articles.ipynb) | Decodes those links and downloads each article's text |
| [kcr_timeline](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-wfcvdc/notebooks/news/kcr_timeline.ipynb) | Turns the collected KCR news into a dated timeline |
| [telangana_news](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-wfcvdc/notebooks/news/telangana_news.ipynb) | Telangana news by place (state, Hyderabad, districts), day by day, decoding links while it gathers |
| [andhrajyothy_sitemaps](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-wfcvdc/notebooks/news/andhrajyothy_sitemaps.ipynb) | Andhra Jyothy stories day by day from the daily sitemaps, newest day backwards |
| [andhrajyothy_wpjson_test](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-wfcvdc/notebooks/news/andhrajyothy_wpjson_test.ipynb) | Quick test of whether Andhra Jyothy's wp-json works from Colab |

## Telegram
| Notebook | What it does |
|---|---|
| [telegram_news](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-wfcvdc/notebooks/telegram/telegram_news.ipynb) | Downloads every PDF from the channels and groups you pick (last 30 days) |
| [telegram_posts_full](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-wfcvdc/notebooks/telegram/telegram_posts_full.ipynb) | Downloads PDFs plus each post's text, links, views, tagged with AP districts and mandals |

## YouTube
| Notebook | What it does |
|---|---|
| [youtube_daily](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-wfcvdc/notebooks/youtube/youtube_daily.ipynb) | New uploads every day from the channels in `channels.csv` (free API quota) |

## Churches and places of worship
| Notebook | What it does |
|---|---|
| [churches_ap_tg](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-wfcvdc/notebooks/churches/churches_ap_tg.ipynb) | Churches in Andhra Pradesh via Google Places (IDs, then coordinates) |
| [churches_tg](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-wfcvdc/notebooks/churches/churches_tg.ipynb) | Same for Telangana |
| [worship_ids_ap](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-wfcvdc/notebooks/churches/worship_ids_ap.ipynb) | Temples and mosques in AP, place IDs only (free) |
| [load_churches_supabase](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-wfcvdc/notebooks/churches/load_churches_supabase.ipynb) | Loads every church row into the Supabase `churches` table |
| [churches_thread](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-wfcvdc/notebooks/churches/thread/churches_thread.ipynb) | Churches per assembly seat and district, maps, charts and a thread draft |

## All places
| Notebook | What it does |
|---|---|
| [all_types_one_mandal](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-wfcvdc/notebooks/places/all_types_one_mandal.ipynb) | All 472 place types in one mandal, place IDs only |
| [all_types_ap](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-wfcvdc/notebooks/places/all_types_ap.ipynb) | All place types across AP, place IDs only, splitting full squares |

## Government and roads
| Notebook | What it does |
|---|---|
| [section4_disclosures](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-wfcvdc/notebooks/section4/section4_disclosures.ipynb) | RTI Section 4 disclosures for every AP and Telangana department, 2021 to 2026 |
| [road_traffic_pilot](https://colab.research.google.com/github/examiner234/political-intell/blob/claude/project-thread-wfcvdc/notebooks/traffic/road_traffic_pilot.ipynb) | AP road count and a one-town traffic pilot |
