import json
BR = 'claude/project-thread-o3uwvn'
RAW = f'https://raw.githubusercontent.com/examiner234/political-intell/{BR}/churches'
cells = []
def md(s): cells.append({'cell_type': 'markdown', 'metadata': {}, 'source': s.strip('\n')})
def code(s): cells.append({'cell_type': 'code', 'metadata': {}, 'execution_count': None, 'outputs': [], 'source': s.strip('\n')})

md('''# Churches in __TITLE__ (Google Places API, New)

1. **Search** each grid square for `church` with Text Search, asking only for place IDs. Google's India price list (updated 16 Dec 2026) lists *Text Search Essentials (IDs Only)* as unlimited free use.
2. **Count**: a cell prints how many churches were found, and how many coordinate calls are free this month, before any are made.
3. **Coordinates** for each place ID: *Place Details Essentials* (70,000 free a month, then $1.50 per 1,000), then *Geocoding by place ID* (its own 70,000 free a month). The notebook stops at 65,000 of each by default, so it never goes into paid use. Whatever is left waits for next month's free quota.
4. **Tag** each church with state, district, mandal, assembly and Lok Sabha seat, and save `__CSV__`.

The search starts with 5 km squares. Google returns at most 60 places for one search (3 pages of 20), so a square that comes back with 60 is split into four 2.5 km squares, then 1.25 km, and so on down to 0.25 km in dense towns. Text Search uses a *location restriction* rectangle, so nothing outside a square comes back; places on a shared edge are counted once by place ID.
Everything is kept in a SQLite file on your Drive, so after a disconnect you just run all the cells again and it carries on where it stopped.

Your API key is typed in when the notebook asks for it. It is not saved anywhere.__EXTRA__''')
code('''# ---- Settings
STATES      = __STATES__
DISTRICTS   = []        # e.g. ['West Godavari'] for a small first run; empty = all districts
START_KM    = 5.0       # first square size (km). A full square is split into four, then again, down to MIN_KM.
SPLIT_AT    = 60        # split when a square returns this many. 60 = Google's maximum; 20 = one page, split sooner
MIN_KM      = 0.25      # smallest square after splitting
QUERY, INCLUDED_TYPE = 'church', 'church'
QPM         = 500       # requests per minute. Check your limit: Cloud console > Google Maps Platform > Quotas
WORKERS     = 8
DETAILS_CAP = 65000     # Place Details Essentials calls this month (free tier is 70,000)
GEOCODE_CAP = 65000     # Geocoding calls this month (free tier is 70,000)
# Raise a cap above 70,000 only if you want to pay: $1.50 per 1,000 extra (Google's India price list).
NAMES_CAP   = __NAMES__   # church names: Place Details Pro calls this month (35,000 free, then $5.10 per 1,000). 0 = off
OUT_DIR     = '/content/drive/MyDrive/political-intell/churches\'''')
code(f'''# ---- Setup: Drive, code and boundary files
import os, sys, urllib.request
from google.colab import drive
drive.mount('/content/drive')
os.makedirs(OUT_DIR, exist_ok=True)
RAW = '{RAW}'
os.makedirs('/content/geo', exist_ok=True)
for f in ['church_core.py', 'geo/mandals_ap_tg.geojson.gz', 'geo/assembly_ap_tg.geojson.gz',
          'geo/lok_sabha_ap_tg.geojson.gz', 'geo/grid_meta.json']:
    dst = '/content/' + f
    if f == 'church_core.py' or not os.path.exists(dst): urllib.request.urlretrieve(RAW + '/' + f, dst)  # code always fresh
    if dst.endswith('.gz') and not os.path.exists(dst[:-3]):
        import gzip, shutil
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
code('''# ---- Plan the search squares (safe to rerun: existing squares are kept)
db = cc.open_db(OUT_DIR + '/churches.sqlite')
mask = mandals.state.isin(STATES)
if DISTRICTS: mask &= mandals.district.str.lower().isin([d.lower() for d in DISTRICTS])
rects = cc.search_plan(mandals, START_KM, meta['lat0'], meta['lng0'], meta['dlat'], meta['dlng'], only=mask)
cc.add_tasks(db, rects, QUERY, START_KM)
left = db.execute("select count(*) from tasks where status='todo'").fetchone()[0]
print(f'{len(rects):,} start squares of {START_KM} km; {left:,} still to search')
print(f'At {QPM}/min that is about {left / QPM / 60:.1f} hours, plus extra pages and split squares.')''')
code('''# ---- Step 1: search (free). Stop any time; rerun this cell to carry on.
try:
    cc.run_search(db, session, API_KEY, QUERY, INCLUDED_TYPE, qpm=QPM, workers=WORKERS, min_km=MIN_KM, split_at=SPLIT_AT)
except cc.Stop as e:
    print('Stopped by Google:', e)
print(dict(db.execute('select status, count(*) from tasks group by status').fetchall()))
print(db.execute('select count(*) from places').fetchone()[0], 'unique place IDs')''')
code('''# ---- Before any detail calls: how many churches, and what the next step will use
import pprint; pprint.pprint(cc.summary(db, DETAILS_CAP, GEOCODE_CAP), sort_dicts=False)''')
code('''# ---- Step 2: coordinates (free up to the caps above; the rest waits for next month)
try:
    n, waiting = cc.run_coords(db, session, API_KEY, DETAILS_CAP, GEOCODE_CAP, qpm=QPM, workers=WORKERS)
    print(n, 'fetched now;', waiting, 'waiting for next month')
except cc.Stop as e:
    print('Stopped by Google:', e)
print(db.execute('select * from usage').fetchall())''')
code('''# ---- Names and every other field up to Pro tier (all Essentials + Pro fields, no Enterprise). Runs only if NAMES_CAP > 0.
# Photos come as references (photo_refs column); this downloads no images, which would be a separate Place Photos call.
# Only churches inside the states in STATES, one lookup per place ID already found. Rerun to carry on.
if NAMES_CAP > 0:
    d0 = pd.read_sql('select place_id, lat, lng from details where lat is not null', db)
    p0 = gpd.GeoDataFrame(d0, geometry=gpd.points_from_xy(d0.lng, d0.lat), crs=4326)
    inside = gpd.sjoin(p0, mandals[mandals.state.isin(STATES)][['geometry']], predicate='within')
    ids = set(inside.place_id)
    done = {r[0] for r in db.execute('select place_id from names')}
    print(f'{len(ids):,} churches in {STATES}; {len(ids - done):,} still need a name; '
          f'{cc.used(db, "place_details_pro"):,} Pro lookups used this month, cap {NAMES_CAP:,}')
    print(cc.run_names(db, session, API_KEY, NAMES_CAP, qpm=QPM, workers=WORKERS, only_ids=ids), 'names fetched now')
print(db.execute('select * from usage').fetchall())''')
code('''# ---- Step 3: tag and save CSV
KEEP_ONLY_STATES = __KEEP__
BORDER_KM = 1       # keep churches sitting on or just over the state line, up to this many km (0 = strict)
ac = gpd.read_file('/content/geo/assembly_ap_tg.geojson')
pc = gpd.read_file('/content/geo/lok_sabha_ap_tg.geojson')
d = pd.read_sql('select n.name, n.business_status, d.*, p.task_id from details d join places p using(place_id) left join names n using(place_id) where d.lat is not null', db)
pts = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.lng, d.lat), crs=4326)
def tag(pts, layer, cols):
    j = gpd.sjoin(pts, layer[cols + ['geometry']], how='left', predicate='within')
    j = j[~j.index.duplicated()][cols]
    miss = j[cols[0]].isna()          # on the coast or a border line: use the nearest polygon
    if miss.any():
        k = gpd.sjoin_nearest(pts[miss].to_crs(32644), layer[cols + ['geometry']].to_crs(32644), how='left')
        j.loc[miss, cols] = k[~k.index.duplicated()][cols].values
    return j
out = pd.concat([pts.drop(columns='geometry'),
                 tag(pts, mandals, ['state', 'district', 'mandal']),
                 tag(pts, ac, ['ac_no_2008', 'ac_name']),
                 tag(pts, pc, ['pc_no', 'pc_name'])], axis=1)
out['maps_link'] = 'https://www.google.com/maps/place/?q=place_id:' + out.place_id
pro = cc.pro_columns(db)
if len(pro): out = out.merge(pro.drop(columns=[c for c in ('displayName',) if c in pro]), on='place_id', how='left')
if KEEP_ONLY_STATES:
    # keep churches in STATES plus those just across the state line, with how far outside they are
    area = mandals[mandals.state.isin(STATES)].to_crs(32644).union_all()
    xy = gpd.GeoSeries(gpd.points_from_xy(out.lng, out.lat), crs=4326).to_crs(32644)
    out['km_outside_state'] = (xy.distance(area).values / 1000).round(2)
    out = out[out.state.isin(STATES) | (out.km_outside_state <= BORDER_KM)]
    print((~out.state.isin(STATES)).sum(), f'churches kept from within {BORDER_KM} km across the border')
out.to_csv(OUT_DIR + '/__CSV__', index=False)
print(len(out), 'churches saved'); print(out.groupby(['state', 'district']).size().to_string())''')
md('''## Optional check: does a bigger square miss churches?
Searches one mandal again with 0.5 km squares into a separate file and compares the place IDs with the main run.''')
code('''CHECK_MANDAL = __CHECK__
chk = cc.open_db(OUT_DIR + '/check_05km.sqlite')
m1 = mandals.mandal.str.strip().str.lower() == CHECK_MANDAL.strip().lower()
if not m1.any():
    import difflib
    raise SystemExit(f'No mandal called {CHECK_MANDAL!r} in the boundary file. Close names: '
                     + ', '.join(difflib.get_close_matches(CHECK_MANDAL, mandals.mandal.tolist(), n=5, cutoff=0.5)))
cc.add_tasks(chk, cc.search_plan(mandals, 0.5, meta['lat0'], meta['lng0'], meta['dlat'], meta['dlng'], only=m1), QUERY, 0.5)
cc.run_search(chk, session, API_KEY, QUERY, INCLUDED_TYPE, qpm=QPM, workers=WORKERS, min_km=0.125, log_every=0)
fine = {r[0] for r in chk.execute('select place_id from places')}
main = {r[0] for r in db.execute('select place_id from places')}
print(len(fine), 'found with 0.5 km squares;', len(fine - main), 'of them not in the main run')''')
nb = {'nbformat': 4, 'nbformat_minor': 5, 'metadata': {'colab': {'provenance': []}, 'kernelspec': {'name': 'python3', 'display_name': 'Python 3'}}, 'cells': cells}
def write(out, **subs):
    import copy
    n = copy.deepcopy(nb)
    for c in n['cells']:
        for k, v in subs.items(): c['source'] = c['source'].replace('__' + k + '__', v)
    json.dump(n, open(out, 'w'), indent=1)
write('churches_ap_tg.ipynb', NAMES='34000', TITLE='Andhra Pradesh', CSV='churches_ap_tg.csv', STATES="['Andhra Pradesh']", KEEP='False', CHECK="'Palacole'   # Palakollu; names as spelt in the government (LGD) file", EXTRA='')
write('churches_tg.ipynb', NAMES='0', TITLE='Telangana', CSV='churches_tg.csv', STATES="['Telangana']", KEEP='True', CHECK="'Khammam Urban'   # names as spelt in the government (LGD) file",
      EXTRA="\n\nThis notebook shares `churches.sqlite` with the Andhra Pradesh run on purpose. Churches the AP run already found near the border are not looked up again, and the monthly caps below count the AP lookups too, so the month stays inside the free tier. It writes its own `churches_tg.csv` and leaves `churches_ap_tg.csv` alone.")
print('cells', len(cells))
