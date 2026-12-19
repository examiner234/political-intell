# Church counts per assembly seat, and an X thread draft

`churches_thread.ipynb` (Colab) reads `churches_ap_tg.csv` and `churches_tg.csv` from Drive (`MyDrive/political-intell/churches`), keeps churches not marked closed, one per place ID, and writes to `.../churches/thread`:
`church_counts.xlsx` (States, Districts, Seats, Method), `church_counts_by_seat.csv`, six 1080x1350 PNGs and `thread_filled.txt` (from `thread_template.txt`).

- `build_seats.py <geo_dir> <out_dir> <ae_constituencies.csv>` builds the small inputs: seat shapes clipped to each state (Polavaram-area mandals moved to 2014 AP seats), current district outlines, Census 2011 population per district (sum of mandals) and per seat (state total spread by each seat's share of registered voters, AP 2024 / TG 2023; area-weighted figure kept too), and each mandal's main seat.
- `thread_core.py`: cleaning, counts, charts, thread filling. `build_thread_nb.py` writes the notebook.
