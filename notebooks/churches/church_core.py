"""Grid search for places of one type (default: churches) with Places API (New).
Step 1 search: Text Search, field mask places.id only (Essentials IDs Only SKU).
Step 2 coords: Place Details Essentials, then Geocoding by place_id, each stopped at a cap.
Step 3 tag: state, district, mandal, assembly and Lok Sabha seat by point in polygon.
State is kept in SQLite, so a rerun carries on where it stopped."""
import sqlite3, time, threading, json, math, datetime, random
from concurrent.futures import ThreadPoolExecutor, as_completed

SEARCH_URL = 'https://places.googleapis.com/v1/places:searchText'
DETAILS_URL = 'https://places.googleapis.com/v1/places/{}'
GEOCODE_URL = 'https://maps.googleapis.com/maps/api/geocode/json'
DETAILS_FIELDS = 'id,location,formattedAddress,shortFormattedAddress,plusCode,types'
MAX_RESULTS = 60          # Text Search (New) returns at most 60 across 3 pages of 20

class RateLimiter:
    def __init__(self, per_minute):
        self.gap = 60.0 / per_minute; self.lock = threading.Lock(); self.next = time.monotonic()
    def wait(self):
        with self.lock:
            now = time.monotonic(); t = max(now, self.next); self.next = t + self.gap
        d = t - time.monotonic()
        if d > 0: time.sleep(d)

class Stop(Exception): pass

def open_db(path):
    db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
    db.execute('pragma journal_mode=wal')
    db.executescript('''
    create table if not exists tasks(id text primary key, query text, s real, w real, n real, e real,
        size_km real, parent text, status text default 'todo', results int, pages int, updated text);
    create table if not exists places(place_id text primary key, query text, task_id text, found_at text);
    create table if not exists details(place_id text primary key, source text, lat real, lng real,
        address text, short_address text, plus_code text, types text, fetched_at text);
    create table if not exists names(place_id text primary key, name text, business_status text, primary_type text, fetched_at text);
    create table if not exists usage(month text, sku text, n int, primary key(month, sku));
    ''')
    return db

def add_tasks(db, rects, query, size_km, parent=None):
    rows = [(f'{query}|{s:.6f},{w:.6f},{n:.6f},{e:.6f}', query, s, w, n, e, size_km, parent) for s, w, n, e in rects]
    db.executemany('insert or ignore into tasks(id,query,s,w,n,e,size_km,parent) values(?,?,?,?,?,?,?,?)', rows)
    return len(rows)

def split4(s, w, n, e):
    ms, mw = (s + n) / 2, (w + e) / 2
    return [(s, w, ms, mw), (s, mw, ms, e), (ms, w, n, mw), (ms, mw, n, e)]

def month(): return datetime.datetime.utcnow().strftime('%Y-%m')

def bump(db, lock, sku, k=1):
    with lock:
        db.execute('insert into usage values(?,?,?) on conflict(month,sku) do update set n=n+?', (month(), sku, k, k))

def used(db, sku):
    r = db.execute('select n from usage where month=? and sku=?', (month(), sku)).fetchone()
    return r[0] if r else 0

def _post(session, limiter, url, body, headers, tries=6):
    for i in range(tries):
        limiter.wait()
        try:
            r = session.post(url, json=body, headers=headers, timeout=30)
        except Exception:
            time.sleep(2 ** i); continue
        if r.status_code == 200: return r.json()
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(min(60, 2 ** i + random.random())); continue
        if r.status_code in (401, 403): raise Stop(f'{r.status_code}: {r.text[:300]}')
        if r.status_code == 400 and 'pageToken' in json.dumps(body):
            time.sleep(2); continue           # page token not ready yet
        raise Stop(f'{r.status_code}: {r.text[:300]}')
    raise Stop('too many retries')

def search_rect(session, limiter, key, query, included_type, s, w, n, e, db=None, lock=None, max_pages=3):
    """Returns (place_ids, pages). Field mask asks for IDs only."""
    headers = {'X-Goog-Api-Key': key, 'X-Goog-FieldMask': 'places.id,nextPageToken'}
    body = {'textQuery': query, 'pageSize': 20,
            'locationRestriction': {'rectangle': {'low': {'latitude': s, 'longitude': w},
                                                  'high': {'latitude': n, 'longitude': e}}}}
    if included_type:
        body['includedType'] = included_type; body['strictTypeFiltering'] = True
    ids, pages = [], 0
    while True:
        j = _post(session, limiter, SEARCH_URL, body, headers); pages += 1
        if db is not None: bump(db, lock, 'text_search_ids_only')
        ids += [p['id'] for p in j.get('places', [])]
        tok = j.get('nextPageToken')
        if not tok or pages >= max_pages: break
        body = dict(body, pageToken=tok)
    return ids, pages

def run_search(db, session, key, query, included_type, qpm=500, workers=8, min_km=0.25, log_every=500, split_at=60):
    """A square that returns split_at results is split in four. 60 is Google's maximum (3 pages of 20).
    split_at=20 asks for one page only and splits sooner: more squares, but no square relies on pages 2 and 3."""
    max_pages = max(1, min(3, -(-split_at // 20)))
    limiter, lock = RateLimiter(qpm), threading.Lock()
    done = 0; t0 = time.time()
    while True:
        todo = db.execute("select id,s,w,n,e,size_km from tasks where status='todo' and query=?", (query,)).fetchall()
        if not todo: break
        def work(t):
            tid, s, w, n, e, size = t
            ids, pages = search_rect(session, limiter, key, query, included_type, s, w, n, e, db, lock, max_pages)
            return t, ids, pages
        for c0 in range(0, len(todo), 1000):      # small batches so a stop or disconnect loses little
          with ThreadPoolExecutor(workers) as ex:
            futs = [ex.submit(work, t) for t in todo[c0:c0 + 1000]]
            for f in as_completed(futs):
                t, ids, pages = f.result()
                tid, s, w, n, e, size = t
                now = datetime.datetime.utcnow().isoformat()
                with lock:
                    db.execute('begin')
                    db.executemany('insert or ignore into places values(?,?,?,?)', [(i, query, tid, now) for i in ids])
                    if len(ids) >= split_at and size / 2 >= min_km - 1e-9:
                        status = 'split'; add_tasks(db, split4(s, w, n, e), query, size / 2, tid)
                    elif len(ids) >= split_at:
                        status = 'capped'      # still full at the smallest size: may miss a few
                    else:
                        status = 'done'
                    db.execute('update tasks set status=?,results=?,pages=?,updated=? where id=?', (status, len(ids), pages, now, tid))
                    db.execute('commit')
                done += 1
                if log_every and done % log_every == 0:
                    left = db.execute("select count(*) from tasks where status='todo'").fetchone()[0]
                    np_ = db.execute('select count(*) from places').fetchone()[0]
                    print(f'{done} cells searched, {left} left, {np_} unique places, {done/(time.time()-t0)*60:.0f} cells/min', flush=True)
    return done

def details_one(session, limiter, key, pid):
    for i in range(6):
        limiter.wait()
        r = session.get(DETAILS_URL.format(pid), headers={'X-Goog-Api-Key': key, 'X-Goog-FieldMask': DETAILS_FIELDS}, timeout=30)
        if r.status_code == 200:
            j = r.json(); loc = j.get('location', {})
            return dict(source='place_details', lat=loc.get('latitude'), lng=loc.get('longitude'),
                        address=j.get('formattedAddress'), short_address=j.get('shortFormattedAddress'),
                        plus_code=(j.get('plusCode') or {}).get('globalCode'), types=','.join(j.get('types', [])))
        if r.status_code == 404: return dict(source='not_found')
        if r.status_code in (429, 500, 502, 503, 504): time.sleep(2 ** i); continue
        raise Stop(f'{r.status_code}: {r.text[:300]}')
    raise Stop('too many retries')

def geocode_one(session, limiter, key, pid):
    for i in range(6):
        limiter.wait()
        r = session.get(GEOCODE_URL, params={'place_id': pid, 'key': key}, timeout=30)
        if r.status_code == 200:
            j = r.json(); st = j.get('status')
            if st == 'OK':
                g = j['results'][0]; loc = g['geometry']['location']
                return dict(source='geocoding', lat=loc['lat'], lng=loc['lng'], address=g.get('formatted_address'),
                            short_address=None, plus_code=(g.get('plus_code') or {}).get('global_code'), types=','.join(g.get('types', [])))
            if st in ('ZERO_RESULTS', 'NOT_FOUND', 'INVALID_REQUEST'): return dict(source='not_found')
            if st == 'OVER_QUERY_LIMIT': time.sleep(2 ** i); continue
            raise Stop(f'geocoding {st}: {j.get("error_message")}')
        if r.status_code >= 500: time.sleep(2 ** i); continue
        raise Stop(f'{r.status_code}: {r.text[:300]}')
    raise Stop('too many retries')

def run_coords(db, session, key, details_cap=65000, geocode_cap=65000, qpm=500, workers=8):
    """Place Details Essentials up to details_cap this month, then Geocoding up to geocode_cap.
    Both caps count only calls made by this notebook; leave room for anything else on the same key."""
    limiter, lock = RateLimiter(qpm), threading.Lock()
    pending = [r[0] for r in db.execute('select p.place_id from places p left join details d using(place_id) where d.place_id is null')]
    plan = []
    room_d = max(0, details_cap - used(db, 'place_details_essentials'))
    room_g = max(0, geocode_cap - used(db, 'geocoding'))
    for pid in pending:
        if room_d > 0: plan.append((pid, 'd')); room_d -= 1
        elif room_g > 0: plan.append((pid, 'g')); room_g -= 1
    def work(x):
        pid, how = x
        if how == 'd':
            res = details_one(session, limiter, key, pid); bump(db, lock, 'place_details_essentials')
        else:
            res = geocode_one(session, limiter, key, pid); bump(db, lock, 'geocoding')
        return pid, res
    n = 0
    with ThreadPoolExecutor(workers) as ex:
        for f in as_completed([ex.submit(work, x) for x in plan]):
            pid, r = f.result(); now = datetime.datetime.utcnow().isoformat()
            with lock:
                db.execute('insert or replace into details values(?,?,?,?,?,?,?,?,?)',
                           (pid, r['source'], r.get('lat'), r.get('lng'), r.get('address'), r.get('short_address'),
                            r.get('plus_code'), r.get('types'), now))
            n += 1
            if n % 1000 == 0: print(f'{n}/{len(plan)} coordinates fetched', flush=True)
    return n, len(pending) - len(plan)

def search_plan(mandals_gdf, start_km, lat0, lng0, dlat, dlng, only=None):
    """Start rectangles on the same grid as cells_500m: blocks of (start_km/0.5) x (start_km/0.5) cells
    that touch a mandal. `only` is a boolean mask over mandals (e.g. one district for a test run)."""
    import numpy as np, shapely
    g = mandals_gdf if only is None else mandals_gdf[only]
    if len(g) == 0: return []        # nothing selected (e.g. a mandal name that isn't in the file)
    k = start_km / 0.5; bl, bw = dlat * k, dlng * k
    minx, miny, maxx, maxy = g.total_bounds
    r0, r1 = int((miny - lat0) // bl), int((maxy - lat0) // bl) + 1
    c0, c1 = int((minx - lng0) // bw), int((maxx - lng0) // bw) + 1
    R, C = np.meshgrid(np.arange(r0, r1), np.arange(c0, c1), indexing='ij'); R, C = R.ravel(), C.ravel()
    S, W = lat0 + R * bl, lng0 + C * bw
    boxes = shapely.box(W, S, W + bw, S + bl)
    tree = shapely.STRtree(g.geometry.values)
    hit = np.unique(tree.query(boxes, predicate='intersects')[0])
    return [(float(S[i]), float(W[i]), float(S[i] + bl), float(W[i] + bw)) for i in hit]

# Every Essentials (IDs Only + Essentials) and Pro field of Place Details (New), from Google's Place Details page,
# Dec 2026. No Enterprise field: any one of those would bill the whole lookup as Enterprise.
ESSENTIALS_FIELDS = ['id', 'attributions', 'consumerAlert', 'movedPlace', 'movedPlaceId', 'photos',
    'addressComponents', 'addressDescriptor', 'adrFormatAddress', 'formattedAddress', 'location', 'plusCode',
    'postalAddress', 'shortFormattedAddress', 'types', 'viewport']
PRO_FIELDS = ['accessibilityOptions', 'businessStatus', 'containingPlaces', 'darkIconBackgroundColor', 'displayName',
    'googleMapsLinks', 'googleMapsTypeLabel', 'googleMapsUri', 'iconBackgroundColor', 'iconMaskBaseUri', 'openingDate',
    'primaryType', 'primaryTypeDisplayName', 'pureServiceAreaBusiness', 'subDestinations', 'timeZone', 'utcOffsetMinutes']
SAFE_FIELDS = ['id', 'displayName', 'businessStatus', 'primaryType']
NAMES_FIELDS = ','.join(SAFE_FIELDS)

def _drop_bad_fields(fields, err_text):
    bad = [f for f in fields if f != 'id' and f in err_text]
    return [f for f in fields if f not in bad] if bad else None

def run_names(db, session, key, names_cap=0, qpm=500, workers=8, only_ids=None, fields=None):
    """Place Details Pro for each place ID that has no Pro lookup yet, up to names_cap calls this month (0 = off).
    Asks for every Essentials and Pro field; the raw answer is kept in table pro_raw."""
    db.execute('create table if not exists pro_raw(place_id text primary key, json text, fetched_at text)')
    fields = list(fields or ESSENTIALS_FIELDS + PRO_FIELDS)
    limiter, lock = RateLimiter(qpm), threading.Lock()
    room = max(0, names_cap - used(db, 'place_details_pro'))
    pending = [r[0] for r in db.execute('select p.place_id from places p left join names n using(place_id) where n.place_id is null')]
    if only_ids is not None:
        keep = set(only_ids); pending = [p for p in pending if p in keep]
    pending = pending[:room]
    if not pending: return 0
    # one test call first: if Google rejects a field name, drop it (a rejected call is not billed)
    for _ in range(5):
        r = session.get(DETAILS_URL.format(pending[0]), headers={'X-Goog-Api-Key': key, 'X-Goog-FieldMask': ','.join(fields)}, timeout=30)
        if r.status_code == 200: bump(db, threading.Lock(), 'place_details_pro')   # the test call counts too
        if r.status_code != 400: break
        smaller = _drop_bad_fields(fields, r.text)
        print('Google refused a field, trying without it:', r.text[:200])
        fields = smaller or SAFE_FIELDS
    mask = ','.join(fields)
    def work(pid):
        for i in range(6):
            limiter.wait()
            r = session.get(DETAILS_URL.format(pid), headers={'X-Goog-Api-Key': key, 'X-Goog-FieldMask': mask}, timeout=30)
            if r.status_code == 200:
                bump(db, lock, 'place_details_pro'); return pid, r.json()
            if r.status_code == 404: bump(db, lock, 'place_details_pro'); return pid, {'businessStatus': 'NOT_FOUND'}
            if r.status_code in (429, 500, 502, 503, 504): time.sleep(2 ** i); continue
            raise Stop(f'{r.status_code}: {r.text[:300]}')
        raise Stop('too many retries')
    n = 0
    for c0 in range(0, len(pending), 1000):
        with ThreadPoolExecutor(workers) as ex:
            for f in as_completed([ex.submit(work, p) for p in pending[c0:c0 + 1000]]):
                pid, j = f.result(); now = datetime.datetime.utcnow().isoformat()
                with lock:
                    db.execute('insert or replace into pro_raw values(?,?,?)', (pid, json.dumps(j, ensure_ascii=False), now))
                    db.execute('insert or replace into names values(?,?,?,?,?)', (pid, (j.get('displayName') or {}).get('text'),
                               j.get('businessStatus'), j.get('primaryType'), now))
                n += 1
        print(f'{n}/{len(pending)} Pro lookups done', flush=True)
    return n

def pro_columns(db):
    """One row per place from pro_raw: simple fields as columns, nested ones as JSON text, photos as a count."""
    import pandas as pd
    try: rows = db.execute('select place_id, json from pro_raw').fetchall()
    except Exception: return pd.DataFrame({'place_id': []})
    out = []
    for pid, js in rows:
        j = json.loads(js); r = {'place_id': pid}
        for k, v in j.items():
            if k in ('id', 'location'): continue
            if k == 'photos':   # references only; the images themselves need a separate Place Photos call
                r['photo_count'] = len(v); r['photo_refs'] = '|'.join(p.get('name', '') for p in v); continue
            if k in ('displayName', 'primaryTypeDisplayName') and isinstance(v, dict): r[k] = v.get('text'); continue
            r['g_' + k] = json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v
        out.append(r)
    return pd.DataFrame(out)

def summary(db, details_cap, geocode_cap):
    total = db.execute('select count(*) from places').fetchone()[0]
    have = db.execute('select count(*) from details').fetchone()[0]
    need = total - have
    rd = max(0, details_cap - used(db, 'place_details_essentials')); rg = max(0, geocode_cap - used(db, 'geocoding'))
    d = min(need, rd); g = min(need - d, rg); wait = need - d - g
    paid_d = max(0, used(db, 'place_details_essentials') + d - 70000); paid_g = max(0, used(db, 'geocoding') + g - 70000)
    return dict(place_ids=total, coords_done=have, coords_needed=need, by_details_now=d, by_geocoding_now=g,
                waiting_for_next_month=wait, est_cost_usd=round((paid_d + paid_g) * 1.5 / 1000, 2),
                used_this_month=dict(db.execute('select sku, n from usage where month=?', (month(),)).fetchall()))
