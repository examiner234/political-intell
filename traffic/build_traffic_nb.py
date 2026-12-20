# Builds road_traffic_pilot.ipynb (run: python3 build_traffic_nb.py)
import json, pathlib
here = pathlib.Path(__file__).parent
core = (here / 'traffic_core.py').read_text()

def md(t): return {'cell_type': 'markdown', 'metadata': {}, 'source': t.strip('\n')}
def code(t): return {'cell_type': 'code', 'metadata': {}, 'execution_count': None, 'outputs': [], 'source': t.strip('\n')}

cells = [
md('''
# AP road traffic: road count and one-town pilot

Runs in four steps. Steps 1 and 2 are free (OpenStreetMap only). Step 3 makes **one** Google call to check that future-time traffic comes back on the road. Step 4 runs the pilot town and stops at `MAX_CALLS`.

Google bills these calls as **Compute Routes Enterprise** (traffic on the road line): 7,000 free a month in India, then $4.50 per 1,000. The default pilot is a few hundred calls, so it stays inside the free 7,000.

Your API key is asked for in step 3 and is never saved.\n\nGoogle's terms: keep these traffic results for at most 30 days, and don't show them on a non-Google map (so the last cell draws plain dots). Results go to Google Drive, `MyDrive/political-intell/traffic/`.
'''),
code('''
# ---- Settings ----
TOWN = 'Amalapuram'                       # pilot town (name is only a label)
CENTER = (16.5787, 82.0061)               # town centre lat, lng
RADIUS_KM = 4                             # roads within this distance of the centre
ROAD_CLASSES = ['trunk', 'primary', 'secondary', 'tertiary']   # add 'residential' for every town street
ROUTE_KM = 3.0                            # each Google call covers up to this much road
BOTH_DIRECTIONS = False                   # True doubles the calls
DATES = {'Tue': '2027-01-19', 'Sun': '2027-01-24'}   # a normal weekday and Sunday, no festival
HOURS = [7, 9, 11, 13, 16, 18, 20, 22]    # IST hours to sample
MAX_CALLS = 3000                          # hard stop (free Enterprise cap is 7,000 a month)
OUT_DIR = '/content/drive/MyDrive/political-intell/traffic'
'''),
code('''
from google.colab import drive
drive.mount('/content/drive')
import os; os.makedirs(OUT_DIR, exist_ok=True)
'''),
code('# ---- Shared code ----\n' + core),
md('''
## Step 1 (free): how many km of road AP has in OpenStreetMap, by class
Optional: Step 2 doesn't need it. Asks the public Overpass servers one class at a time. Big classes (residential, service) can take several minutes or time out; they are then marked skipped and the rest still finish. Run this cell even if you skip, because Step 2 uses its helper code (set RUN_STEP_1 = False to skip the counting).
'''),
code('''
RUN_STEP_1 = True   # set to False to skip this step; Step 2 doesn't need it
import requests, csv, time
OVERPASS = ['https://overpass-api.de/api/interpreter', 'https://overpass.kumi.systems/api/interpreter',
            'https://maps.mail.ru/osm/tools/overpass/api/interpreter']

def overpass_json(q, timeout=1000):
    """returns parsed JSON; tries each mirror; raises with a plain message if all fail"""
    problems = []
    for url in OVERPASS:
        for attempt in range(2):
            try:
                r = requests.post(url, data={'data': q}, timeout=timeout)
            except Exception as e:
                problems.append(f'{url.split("/")[2]}: {type(e).__name__}'); time.sleep(10); continue
            if r.status_code != 200:
                problems.append(f'{url.split("/")[2]}: HTTP {r.status_code}'); time.sleep(20); continue
            try:
                d = r.json()
                if not isinstance(d, dict): raise ValueError
            except ValueError:
                import re
                msg = re.sub(r'<[^>]+>', ' ', r.text); msg = ' '.join(msg.split())
                msg = msg[msg.find('Error'):][:100] if 'Error' in msg else msg[:100]
                problems.append(f'{url.split("/")[2]}: error page ({msg})'); time.sleep(30); continue
            if d.get('remark') and not d.get('elements'):
                problems.append(f'{url.split("/")[2]}: {d["remark"][:80]}'); time.sleep(20); continue
            return d
    raise RuntimeError('; '.join(problems[-3:]))

def to_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0

if RUN_STEP_1:
    classes = ['motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential',
               'living_street', 'service', 'track']
    rows = []
    for c in classes:
        q = (f'[out:json][timeout:600];area["ISO3166-2"="IN-AP"]->.a;'
             f'way["highway"~"^{c}(_link)?$"](area.a);make s k=sum(length()),n=count(ways);out;')
        try:
            d = overpass_json(q)
            tags = (d.get('elements') or [{}])[0].get('tags', {})
            km = to_float(tags.get('k')) / 1000
            rows.append({'class': c, 'km': round(km), 'segments_500m': round(km * 2),
                         'ways': int(to_float(tags.get('n'))), 'error': ''})
            print(f'{c:13s} {km:9,.0f} km')
        except Exception as e:
            rows.append({'class': c, 'km': None, 'segments_500m': None, 'ways': None, 'error': str(e)[:200]})
            print(f'{c:13s} skipped: {str(e)[:160]}')
        time.sleep(5)
    with open(f'{OUT_DIR}/ap_road_km_osm.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, ['class', 'km', 'segments_500m', 'ways', 'error']); w.writeheader(); w.writerows(rows)
    print('Saved ap_road_km_osm.csv. A skipped class is fine; go on to Step 2.')
else:
    print('Step 1 skipped.')
'''),
md('''
## Step 2 (free): the pilot town's roads by class, cut into routes\nPrints km of each road class inside the circle, and named streets that OpenStreetMap calls residential but may be main roads. To include such a street, add 'residential' to ROAD_CLASSES.
'''),
code('''
lat, lng = CENTER
ALL = ['trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential']
rx = '|'.join(ALL)
q = (f'[out:json][timeout:300];way["highway"~"^({rx})(_link)?$"]'
     f'(around:{int(RADIUS_KM*1000)},{lat},{lng});out geom tags;')
data = overpass_json(q, timeout=400)\nif not data.get('elements'):\n    raise RuntimeError('OpenStreetMap returned no roads here. Check CENTER and RADIUS_KM, or run this cell again in a minute.')
all_ways = [{'id': e['id'], 'highway': e['tags']['highway'], 'name': e['tags'].get('name', ''),
             'ref': e['tags'].get('ref', ''), 'oneway': e['tags'].get('oneway', 'no'),
             'lanes': e['tags'].get('lanes', ''),
             'pts': [(g['lat'], g['lon']) for g in e['geometry']]} for e in data['elements'] if 'geometry' in e]

# km by class, counting only the parts inside the circle
def km_inside(pts):
    m = 0.0
    for a, b in zip(pts, pts[1:]):
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        if hav(mid, CENTER) <= RADIUS_KM * 1000:
            m += hav(a, b)
    return m / 1000
by_cls = {}
for w in all_ways:
    c = w['highway'].replace('_link', '')
    by_cls[c] = by_cls.get(c, 0) + km_inside(w['pts'])
print(f'Road km within {RADIUS_KM} km of {TOWN} centre, by OSM class:')
for c in ALL:
    print(f'  {c:13s} {by_cls.get(c, 0):7.1f} km')
major = sum(by_cls.get(c, 0) for c in ROAD_CLASSES)
print(f'  major (ROAD_CLASSES) {major:.1f} km = about {round(major*2)} pieces of 500 m')

# named streets tagged residential/unclassified that may really be main roads
susp = [(round(km_inside(w['pts']), 2), w['highway'], w['name'], w['lanes']) for w in all_ways
        if w['highway'] in ('residential', 'unclassified') and w['name'] and km_inside(w['pts']) > 0.3]
susp.sort(reverse=True)
print('Longest named streets tagged residential/unclassified (check if any are main roads):')
for r in susp[:15]: print('  ', r)

ways = [w for w in all_ways if w['highway'].replace('_link', '') in ROAD_CLASSES]
lines = merge_ways(ways)
routes = cut_routes(lines, route_km=ROUTE_KM)
if BOTH_DIRECTIONS:
    routes += [dict(r, route_id=r['route_id'] + 'r', pts=r['pts'][::-1]) for r in routes]
slots = departures_for(DATES, HOURS)
road_km = sum(r['len_m'] for r in routes) / 1000
print(f'{len(ways)} OSM ways -> {len(lines)} roads -> {len(routes)} routes, {road_km:.1f} km')
print(f'{len(slots)} time slots -> {len(routes)*len(slots)} Google calls (limit {MAX_CALLS})')
json.dump(routes, open(f'{OUT_DIR}/{TOWN}_routes.json', 'w'))
'''),
md('''
## Step 3 (1 call): check that Google returns traffic on the road for a future time
Paste your key when asked. If this says `no_intervals`, stop here and tell Claude: the plan then switches to per-segment travel times.
'''),
code('''
from getpass import getpass
API_KEY = getpass('Paste your Google Maps API key: ')
URL = 'https://routes.googleapis.com/directions/v2:computeRoutes'
HDR = {'X-Goog-Api-Key': API_KEY, 'X-Goog-FieldMask': FIELD_MASK, 'Content-Type': 'application/json'}
def call(route, slot):
    for attempt in range(4):
        r = requests.post(URL, headers=HDR, json=route_body(route, slot['depart_utc']), timeout=60)
        if r.status_code == 200:
            return r.json()
        if r.status_code in (429, 500, 503):
            time.sleep(5 * (attempt + 1)); continue
        return {'error': r.status_code, 'text': r.text[:300]}
    return {'error': 'retries'}

test_route = max(routes, key=lambda r: r['len_m'])
test_slot = [s for s in slots if s['hour'] == 18][0]
resp = call(test_route, test_slot)
if 'error' in resp:
    print('Google said:', resp)
else:
    segs, meta = segments_from_response(resp, test_route)
    print(test_route['name'], test_slot['slot'], meta)
    for s in segs[:8]: print(s['seg_id'], s['congestion'], s['share_slow'], s['share_jam'])
'''),
md('''
## Step 4: run the whole pilot town
Saves every answer as it goes, so re-running skips what is done. Stops at `MAX_CALLS`.
'''),
code('''
from concurrent.futures import ThreadPoolExecutor
raw_path = f'{OUT_DIR}/{TOWN}_raw.jsonl'
done = set()
if os.path.exists(raw_path):
    for line in open(raw_path):
        d = json.loads(line); done.add((d['route_id'], d['slot']))
jobs = [(r, s) for s in slots for r in routes if (r['route_id'], s['slot']) not in done]
jobs = jobs[:max(0, MAX_CALLS - len(done))]
print(f'{len(done)} done before, {len(jobs)} to call now')
def work(job):
    r, s = job
    return {'route_id': r['route_id'], 'slot': s['slot'], 'resp': call(r, s)}
with open(raw_path, 'a') as f, ThreadPoolExecutor(5) as ex:
    for i, res in enumerate(ex.map(work, jobs), 1):
        f.write(json.dumps(res) + '\\n')
        if i % 50 == 0: f.flush(); print(i, 'calls')
print('Finished calls')
'''),
md('''
## Step 5: the pilot table and a map
`{TOWN}_segments.csv`: one row per 500 m piece of road per time slot. `congestion` is 0 (all normal) to 2 (all jammed).
'''),
code('''
import pandas as pd
rmap = {r['route_id']: r for r in routes}
smap = {s['slot']: s for s in slots}
rows, metas = [], []
for line in open(raw_path):
    d = json.loads(line)
    if d['route_id'] not in rmap or d['slot'] not in smap:
        continue   # from an earlier run with other settings
    if 'error' in d['resp']:
        metas.append({'route_id': d['route_id'], 'slot': d['slot'], 'status': 'error'}); continue
    segs, meta = segments_from_response(d['resp'], rmap[d['route_id']])
    s = smap[d['slot']]
    metas.append(dict(meta, route_id=d['route_id'], slot=d['slot']))
    for g in segs:
        rows.append(dict(g, town=TOWN, slot=d['slot'], day_type=s['day_type'], hour=s['hour'],
                         date=s['date'], route_delay_ratio=meta['delay_ratio']))
seg = pd.DataFrame(rows); meta = pd.DataFrame(metas)
seg.to_csv(f'{OUT_DIR}/{TOWN}_segments.csv', index=False)
meta.to_csv(f'{OUT_DIR}/{TOWN}_calls.csv', index=False)
print(meta['status'].value_counts())
print('Routes Google bent off our road (returned length > 1.3x asked):',
      int((meta.get('route_m', 0) > 1.3 * meta.get('asked_m', 1)).sum()))
pivot = seg.pivot_table(index='hour', columns='day_type', values='congestion', aggfunc='mean').round(2)
print('Average congestion by hour:'); print(pivot)
quiet = (seg.groupby(['road', 'day_type', 'hour'])['congestion'].mean().reset_index()
            .sort_values(['road', 'congestion']).groupby('road').head(2))
quiet.to_csv(f'{OUT_DIR}/{TOWN}_quietest_hours.csv', index=False)
print(quiet.head(20))
'''),
code('''
# Plain dot chart, no background map: Google's terms don't allow its traffic results on a non-Google map.
import matplotlib.pyplot as plt
SHOW_SLOT = 'Tue_18'
d = seg[seg.slot == SHOW_SLOT]
plt.figure(figsize=(7, 7))
plt.scatter(d.mid_lng, d.mid_lat, c=d.congestion.fillna(0), cmap='RdYlGn_r', vmin=0, vmax=2, s=18)
plt.colorbar(label='congestion 0 normal to 2 jammed'); plt.title(f'{TOWN} {SHOW_SLOT}')
plt.gca().set_aspect('equal'); plt.show()
'''),
]
nb = {'cells': cells, 'metadata': {'kernelspec': {'name': 'python3', 'display_name': 'Python 3'},
      'colab': {'provenance': []}}, 'nbformat': 4, 'nbformat_minor': 5}
(here / 'road_traffic_pilot.ipynb').write_text(json.dumps(nb, indent=1))
print('wrote road_traffic_pilot.ipynb')
