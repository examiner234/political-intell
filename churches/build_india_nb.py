"""Writes india_ids.ipynb: free place IDs only (Text Search IDs Only) for churches, Hindu temples and mosques
across India, state by state, same adaptive grid as the AP notebooks. No Details, Geocoding or Pro calls."""
import json
BR = 'claude/project-thread-o3uwvn'
RAW = f'https://raw.githubusercontent.com/examiner234/political-intell/{BR}/churches'
cells = []
def md(s): cells.append({'cell_type': 'markdown', 'metadata': {}, 'source': s.strip('\n')})
def code(s): cells.append({'cell_type': 'code', 'metadata': {}, 'execution_count': None, 'outputs': [], 'source': s.strip('\n')})
md('''# Churches, temples and mosques across India: place IDs only (free)

Same grid search as the AP notebooks: 5 km squares, split into four when a square comes back with 60 places, down to 0.25 km.
It asks Google for **place IDs only** (*Text Search Essentials IDs Only*, unlimited free in Google's India price list), and makes no Place Details, Geocoding or Pro calls.

Boundaries: 767 districts in 36 states and UTs, from the government LGD file (ramSeraph/indian_admin_boundaries, CC0).
One SQLite file per type in your Drive (`india_church.sqlite`, `india_temple.sqlite`, `india_mosque.sqlite`). Stop any time and rerun the same cell: it carries on.

1. Run the setup cells, then **Test** (Goa, churches only).
2. If the test looks right, run **All India**. It goes state by state, about 147,000 start squares per type.''')
code('''# ---- Settings
TYPES = [                      # (label, text query, Google place type)
    ('church', 'church', 'church'),
    ('temple', 'hindu temple', 'hindu_temple'),
    ('mosque', 'mosque', 'mosque'),
]
STATES   = []                  # empty = all of India, or e.g. ['Kerala', 'Goa']
START_KM = 5.0
MIN_KM   = 0.25
QPM      = 500                 # requests per minute: Cloud console > Google Maps Platform > Quotas
WORKERS  = 8
OUT_DIR  = '/content/drive/MyDrive/political-intell/india_places\'''')
code(f'''# ---- Setup: Drive, code and boundaries
import os, sys, urllib.request, gzip, shutil
from google.colab import drive
drive.mount('/content/drive')
os.makedirs(OUT_DIR, exist_ok=True)
RAW = '{RAW}'
os.makedirs('/content/geo', exist_ok=True)
for f in ['church_core.py', 'geo/districts_india.geojson.gz', 'geo/grid_meta.json']:
    dst = '/content/' + f
    if f == 'church_core.py' or not os.path.exists(dst): urllib.request.urlretrieve(RAW + '/' + f, dst)
    if dst.endswith('.gz') and not os.path.exists(dst[:-3]):
        with gzip.open(dst) as a, open(dst[:-3], 'wb') as b: shutil.copyfileobj(a, b)
sys.path.insert(0, '/content')
import json, requests, geopandas as gpd, pandas as pd
import importlib, church_core as cc; importlib.reload(cc)
meta = json.load(open('/content/geo/grid_meta.json'))
districts = gpd.read_file('/content/geo/districts_india.geojson')
print(len(districts), 'districts in', districts.state.nunique(), 'states and UTs')''')
code('''# ---- API key (typed here, not saved)
from getpass import getpass
API_KEY = getpass('Paste your Google Maps API key: ')
session = requests.Session()

def run(label, query, gtype, states):
    db = cc.open_db(f'{OUT_DIR}/india_{label}.sqlite')
    for st in states:
        rects = cc.search_plan(districts, START_KM, meta['lat0'], meta['lng0'], meta['dlat'], meta['dlng'],
                               only=districts.state == st)
        cc.add_tasks(db, rects, query, START_KM)
        left = db.execute("select count(*) from tasks where status='todo'").fetchone()[0]
        if not left: continue
        print(f'== {label} / {st}: {len(rects):,} start squares, {left:,} to search', flush=True)
        cc.run_search(db, session, API_KEY, query, gtype, qpm=QPM, workers=WORKERS, min_km=MIN_KM, log_every=2000)
        print(f'   {db.execute("select count(*) from places").fetchone()[0]:,} {label} IDs so far', flush=True)
    return db''')
code('''# ---- Test: Goa, churches only (about 190 squares, a few minutes)
db = run('church', 'church', 'church', ['Goa'])
print(dict(db.execute('select status, count(*) from tasks group by status').fetchall()))
print(db.execute('select count(*) from places').fetchone()[0], 'church IDs')''')
code('''# ---- All India: state by state, smallest first so you see progress quickly. Rerun to carry on.
order = districts.assign(a=districts.to_crs(6933).area).groupby('state').a.sum().sort_values().index.tolist()
states = [s for s in order if not STATES or s in STATES]
try:
    for label, query, gtype in TYPES:
        run(label, query, gtype, states)
except cc.Stop as e:
    print('Stopped by Google:', e)''')
code('''# ---- Save CSV per type: place ID, the square that found it, state and district at the square's centre
for label, query, gtype in TYPES:
    db = cc.open_db(f'{OUT_DIR}/india_{label}.sqlite')
    d = pd.read_sql('select p.place_id, t.s, t.w, t.n, t.e, t.size_km from places p join tasks t on t.id = p.task_id', db)
    if d.empty: continue
    pts = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy((d.w + d.e) / 2, (d.s + d.n) / 2), crs=4326)
    j = gpd.sjoin(pts, districts[['state', 'district', 'geometry']], how='left', predicate='within')
    out = j[~j.index.duplicated()].drop(columns=['geometry', 'index_right'])
    out.insert(1, 'type', label)
    out.to_csv(f'{OUT_DIR}/india_{label}_ids.csv', index=False)
    print(label, len(out)); print(out.state.value_counts().head(10).to_string())''')
nb = {'nbformat': 4, 'nbformat_minor': 5, 'metadata': {'colab': {'provenance': []}, 'kernelspec': {'name': 'python3', 'display_name': 'Python 3'}}, 'cells': cells}
json.dump(nb, open('india_ids.ipynb', 'w'), indent=1)
print('cells', len(cells))
