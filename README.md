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
