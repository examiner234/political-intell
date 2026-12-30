# Kakinada local news, 2026 run (Dec 30)

Same steps as 2025 on the 2026 file (7,444 items, Jan 1 to Dec 29): `load_items.py` (unchanged) gave kakinada_2026.sqlite;
`make_reactions_csv.py` gives the reactions table; each `*_2026/` folder rebuilds one page. Scripts read and write in the
project files folder kakinada_news/out/ and pass every page through out/scrub.py clean().
Placed in district (mandal, panchayat or city area): 85.5% (2025: 92%); 198 to review.
