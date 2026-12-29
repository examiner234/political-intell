# Kakinada local news (step 1: load and tag places)

- `kakinada_news_load.ipynb`: Colab notebook. Raw CSV -> SQLite (`items_raw` as-is, `items` with article ID and place).
- `load_items.py`: the loader. Article ID = `LN-YYYYMMDD-POST_ID`.
- `match_places.py`: place finder. Title prefix before ':' first, then title, then text. Telugu words are spelled out in Latin letters and compared with LGD names. A name that fits more than one mandal is marked for review.
- `places_kakinada.csv`: 309 Kakinada panchayats + 21 mandals with AC and Lok Sabha seat (panchayat centre inside the AC outline), plus other AP mandals marked outside. Built by `build_places.py` from the project's geo files.

First run on 2025 (6,041 items): 92% placed inside Kakinada district (mandal 4,868, panchayat 503, city/area 188), 164 district-wide only, 105 outside the district, 213 none, 122 to review.
Limits: "కాకినాడ" alone is read as Kakinada city; weather lists take the first town named; a mandal's AC is the AC most of its panchayats fall in.
