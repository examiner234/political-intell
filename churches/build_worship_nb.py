"""Writes worship_ids_ap.ipynb: place IDs only (free Text Search IDs Only) for Hindu temples and mosques in AP,
on the same adaptive grid as the church notebook. No Place Details, Geocoding or Pro calls."""
import json
BR = 'claude/project-thread-o3uwvn'
RAW = f'https://raw.githubusercontent.com/examiner234/political-intell/{BR}/churches'
cells = []
def md(s): cells.append({'cell_type': 'markdown', 'metadata': {}, 'source': s.strip('\n')})
def code(s): cells.append({'cell_type': 'code', 'metadata': {}, 'execution_count': None, 'outputs': [], 'source': s.strip('\n')})
md('''# Temples and mosques in Andhra Pradesh: place IDs only (free)

Same grid search as the church notebook: 5 km squares, and any square that comes back with 60 places (Google's maximum for one search) is split into four, down to 0.25 km.
Every search asks Google for **place IDs only** (*Text Search Essentials IDs Only*, listed as unlimited free use in Google's India price list). This notebook makes **no** Place Details, Geocoding or Pro calls, so it costs nothing.

Each type has its own SQLite file on Drive (`temples_ap.sqlite`, `mosques_ap.sqlite`), so a disconnect loses nothing: run all again and it carries on.
The CSV gives each place ID with its type and the search square that found it. District, mandal and seat come from that square's centre, so they are approximate near boundaries; exact locations come later with a details step.

Your API key is typed in when the notebook asks for it. It is not saved anywhere.''')
code('''# ---- Settings
STATES   = ['Andhra Pradesh']
DISTRICTS = []          # e.g. ['Krishna'] for a small first run; empty = all districts
TYPES    = [            # (label, text query, Google place type). Remove a line to skip that type.
    ('temple', 'hindu temple', 'hindu_temple'),
    ('mosque', 'mosque', 'mosque'),
]
START_KM = 5.0
MIN_KM   = 0.25
QPM      = 500          # requests per minute. Check your limit: Cloud console > Google Maps Platform > Quotas
WORKERS  = 8
OUT_DIR  = '/content/drive/MyDrive/political-intell/churches\'''')
code(f'''# ---- Setup: Drive, code and boundary files
import os, sys, urllib.request, gzip, shutil
from google.colab import drive
drive.mount('/content/drive')
os.makedirs(OUT_DIR, exist_ok=True)
RAW = '{RAW}'
os.makedirs('/content/geo', exist_ok=True)
for f in ['church_core.py', 'geo/mandals_ap_tg.geojson.gz', 'geo/assembly_ap_tg.geojson.gz',
          'geo/lok_sabha_ap_tg.geojson.gz', 'geo/grid_meta.json']:
    dst = '/content/' + f
    if f == 'church_core.py' or not os.path.exists(dst): urllib.request.urlretrieve(RAW + '/' + f, dst)
    if dst.endswith('.gz') and not os.path.exists(dst[:-3]):
        with gzip.open(dst) as a, open(dst[:-3], 'wb') as b: shutil.copyfileobj(a, b)
sys.path.insert(0, '/content')
import json, requests, geopandas as gpd, pandas as pd
import importlib, church_core as cc; importlib.reload(cc)
meta = json.load(open('/content/geo/grid_meta.json'))
mandals = gpd.read_file('/content/geo/mandals_ap_tg.geojson')
print(len(mandals), 'mandals loaded')''')
code('''# ---- API key (typed here, not saved)
from getpass import getpass
API_KEY = getpass('Paste your Google Maps API key: ')
session = requests.Session()''')
code('''# ---- Search (free, IDs only). Stop any time; rerun this cell to carry on.
mask = mandals.state.isin(STATES)
if DISTRICTS: mask &= mandals.district.str.lower().isin([d.lower() for d in DISTRICTS])
rects = cc.search_plan(mandals, START_KM, meta['lat0'], meta['lng0'], meta['dlat'], meta['dlng'], only=mask)
dbs = {}
for label, query, gtype in TYPES:
    db = dbs[label] = cc.open_db(f'{OUT_DIR}/{label}s_ap.sqlite')
    cc.add_tasks(db, rects, query, START_KM)
    left = db.execute("select count(*) from tasks where status='todo'").fetchone()[0]
    print(f'== {label}: {len(rects):,} start squares, {left:,} still to search')
    try:
        cc.run_search(db, session, API_KEY, query, gtype, qpm=QPM, workers=WORKERS, min_km=MIN_KM)
    except cc.Stop as e:
        print('Stopped by Google:', e); break
    print(dict(db.execute('select status, count(*) from tasks group by status').fetchall()))
    print(db.execute('select count(*) from places').fetchone()[0], f'unique {label} place IDs')''')
code('''# ---- Save CSV: place ID, type, the square that found it, and tags from that square's centre
ac = gpd.read_file('/content/geo/assembly_ap_tg.geojson')
pc = gpd.read_file('/content/geo/lok_sabha_ap_tg.geojson')
frames = []
for label, query, gtype in TYPES:
    db = dbs.get(label) or cc.open_db(f'{OUT_DIR}/{label}s_ap.sqlite')
    d = pd.read_sql('select p.place_id, t.s, t.w, t.n, t.e, t.size_km from places p join tasks t on t.id = p.task_id', db)
    d.insert(1, 'type', label)
    frames.append(d)
d = pd.concat(frames, ignore_index=True)
d['centre_lat'] = (d.s + d.n) / 2; d['centre_lng'] = (d.w + d.e) / 2
pts = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.centre_lng, d.centre_lat), crs=4326)
def tag(pts, layer, cols):
    j = gpd.sjoin(pts, layer[cols + ['geometry']], how='left', predicate='within')
    j = j[~j.index.duplicated()][cols]
    miss = j[cols[0]].isna()
    if miss.any():
        k = gpd.sjoin_nearest(pts[miss].to_crs(32644), layer[cols + ['geometry']].to_crs(32644), how='left')
        j.loc[miss, cols] = k[~k.index.duplicated()][cols].values
    return j
out = pd.concat([pts.drop(columns='geometry'),
                 tag(pts, mandals, ['state', 'district', 'mandal']),
                 tag(pts, ac, ['ac_no_2008', 'ac_name']),
                 tag(pts, pc, ['pc_no', 'pc_name'])], axis=1)
out = out.rename(columns={'s': 'square_south', 'w': 'square_west', 'n': 'square_north', 'e': 'square_east', 'size_km': 'square_km'})
out['maps_link'] = 'https://www.google.com/maps/place/?q=place_id:' + out.place_id
out.to_csv(OUT_DIR + '/temples_mosques_ap_ids.csv', index=False)
print(out.groupby('type').size().to_string()); print(out.groupby(['type', 'district']).size().unstack(0).to_string())''')
nb = {'nbformat': 4, 'nbformat_minor': 5, 'metadata': {'colab': {'provenance': []}, 'kernelspec': {'name': 'python3', 'display_name': 'Python 3'}}, 'cells': cells}
json.dump(nb, open('worship_ids_ap.ipynb', 'w'), indent=1)
print('cells', len(cells))
