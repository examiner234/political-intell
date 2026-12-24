"""Writes places_pictures.ipynb: colourful state and Lok Sabha pictures from any churches (or other places) file."""
import json
BR = 'claude/project-thread-sk7my8'
RAW = f'https://raw.githubusercontent.com/examiner234/political-intell/{BR}/churches'
cells = []
def md(s): cells.append({'cell_type': 'markdown', 'metadata': {}, 'source': s.strip('\n')})
def code(s): cells.append({'cell_type': 'code', 'metadata': {}, 'execution_count': None, 'outputs': [], 'source': s.strip('\n')})
md('''# Colourful pictures from a places file (churches, temples, mosques...)

Give it one file of places in AP and/or Telangana and it makes, for each state:
- one picture of the whole state with every place as a small dot, coloured by how dense the area is,
- one picture of the whole state by Lok Sabha seat, and
- one picture per Lok Sabha seat with its 7 assembly seats,

with counts and per 1,000 people (Census 2011), your X handle at the bottom, plus a counts CSV.

**The file:** a CSV or Excel file in your Drive. It needs only two columns, `lat` and `lng` (or `latitude`, `longitude`).
These are used if present: `place_id` (to remove duplicates), `name` (church types, churches only), `business_status` (closed places are dropped),
`state`, `district`, `mandal`, `ac_no_2008`. Anything missing is filled from the coordinates.
The church files from the church notebooks already have all of these.

Set the file and the word for the place below, then Run all.''')
code('''# ---- Settings
FILE       = '/content/drive/MyDrive/political-intell/churches/churches_ap_tg.csv'   # your places file (CSV or Excel)
MORE_FILES = ['/content/drive/MyDrive/political-intell/churches/churches_tg.csv']   # more files to add, or []
PLACE_WORD = 'churches'          # e.g. 'temples', 'mosques'. Church types are shown only for 'churches'
DATA_DATE  = 'Dec 2026'          # when the places were collected, printed at the bottom
HANDLE     = 'x.com/ilastindian'
OUT        = '/content/drive/MyDrive/political-intell/pictures/' + PLACE_WORD + '/'
''')
code(f'''# ---- Setup
import os, sys, urllib.request, importlib
from google.colab import drive
drive.mount('/content/drive')
RAW = '{RAW}'
T = '/content/places/'; os.makedirs(T, exist_ok=True); os.makedirs(OUT, exist_ok=True)
for f in ['thread/thread_core.py', 'thread/classify.py', 'thread/seat_population.csv', 'thread/district_population.csv',
          'thread/mandal_main_seat.csv', 'thread/districts_ap_tg.geojson.gz', 'thread/seats_ap_tg.geojson.gz', 'thread/seat_pc.csv', 'thread/pc_ap_tg.geojson.gz',
          'thread/polling_stations_2017.csv', 'geo/mandals_ap_tg.geojson.gz']:
    urllib.request.urlretrieve(RAW + '/' + f, T + f.split('/')[-1])
sys.path.insert(0, T)
import pandas as pd, thread_core as tc; importlib.reload(tc)
tc.PLACE_WORD, tc.PLACE_DATE, tc.CHURCH_TYPES = PLACE_WORD, DATA_DATE, PLACE_WORD == 'churches'
print('ready')''')
code('''# ---- Read, tag, count
seat_geo = tc.read_geo(T + 'seats_ap_tg.geojson.gz')
d = tc.read_churches([FILE] + MORE_FILES)
d, n = tc.fill_tags(d, tc.read_geo(T + 'mandals_ap_tg.geojson.gz'), seat_geo)
print(n, 'places tagged with state, district, mandal and seat from their coordinates')
tc.POLLING = (pd.read_csv(T + 'polling_stations_2017.csv'), seat_geo)   # places city places in the right seat
d, log = tc.clean(d, pd.read_csv(T + 'mandal_main_seat.csv'))
print(f"{log['in_ap_tg']:,} {PLACE_WORD} in AP and Telangana after removing closed ones and duplicates")
st, dd, s = tc.summarise(d, pd.read_csv(T + 'seat_population.csv'), pd.read_csv(T + 'district_population.csv'))
s, p = tc.pc_summary(s, pd.read_csv(T + 'seat_pc.csv'))
s.to_csv(OUT + f'{PLACE_WORD}_by_seat.csv', index=False); p.to_csv(OUT + f'{PLACE_WORD}_by_lok_sabha.csv', index=False)
display(st)''')
code('''# ---- Colourful pictures
from IPython.display import Image, display
pg = tc.read_geo(T + 'pc_ap_tg.geojson.gz')
SRC = ''
for state, k in tc.SHORT.items():
    if not (s.state == state).any() or s[s.state == state].churches.sum() == 0: continue
    k = k.lower()
    tc.dots_png_color(d, seat_geo, pg, state, OUT + f'dots_{k}_color.png', HANDLE)          # every place as a dot
    tc.state_png_color(p, d, pg, state, OUT + f'state_{k}_color.png', SRC, HANDLE)
    for n in p[p.state == state].pc_no:
        tc.pc_png_color(s, p, d, seat_geo, state, n, OUT + f'pc_{k}_{int(n):02d}_color.png', SRC, HANDLE)
print(len([f for f in os.listdir(OUT) if f.endswith('.png')]), 'pictures saved to', OUT)
for f in ['dots_ap_color.png', 'dots_tg_color.png']:
    if os.path.exists(OUT + f): display(Image(OUT + f, width=420))
for f in []:
    if f.endswith('.png'): display(Image(OUT + f, width=420))''')
nb = {'nbformat': 4, 'nbformat_minor': 5, 'metadata': {'colab': {'provenance': []}, 'kernelspec': {'name': 'python3', 'display_name': 'Python 3'}}, 'cells': cells}
json.dump(nb, open('places_pictures.ipynb', 'w'), indent=1)
print('cells', len(cells))
