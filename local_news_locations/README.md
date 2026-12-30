# Local news place names -> state and district (30 Dec 2026)
Source: two lists from harish of unique place names (RES2) with post counts, 2025 and 2026 ("local news data": never name the provider).
- raw/res2_unique_2025.csv (10,916 names), raw/res2_unique_2026.csv (11,225). Combined: 16,166 names.
- lgd/: LGD dump dated 2026-12-08 via github in-rolls/lgd (lgd_village_gp_crosswalk.parquet: villages with current district and sub-district; lgd_gram_panchayats.parquet). AP 28 districts (incl. Markapuram, Polavaram), TG 33, TN 38.
- scripts/match.py (run: python3 -I scripts/match.py; needs pandas, pyarrow, rapidfuzz), scripts/manual.py (hand list of towns, city areas, old district names).
- out/location_state_district.csv: name, posts_2025, posts_2026, state, district, level, mandal_or_taluk, match_method, confidence, note.
- out/to_review.csv: rows with no district (3,023; 1,861 have the state). out/district_summary.csv: names and posts per district.
Method: exact name, then spelling variants (phonetic key), then fuzzy (score 92+, AP/TG/TN/PY only). Higher level wins (district > mandal/taluk > block > village). Same name in several districts: picked only when that mandal already has 3+ other names from this data and 3x the next (confidence low), else left to review. Outside AP/TG/TN/PY only district-level names kept.
Result: 13,143 placed (TN 5,523, TG 4,890, AP 2,644, PY 51, MH 33, Odisha 2), 95% of posts. Confidence high 2,146 / medium 10,249 / low 748.

## Colab: settle the names left to review (30 Dec 2026)
resolve_places_2026.ipynb (built by build_nb.py, logic in resolve_core.py) reads the full 2026 file from Drive political-intell/local_news_2026 in parts and settles review names by: state-like columns learned from placed names, where the same reporters post, and district names in Telugu/Tamil text. Writes location_state_district_v2.csv, to_review_v2.csv, district_counts_2026.csv to Drive political-intell/local_news_locations/.
