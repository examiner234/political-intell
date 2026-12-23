"""All place types over a big area, IDs only (free Text Search Essentials IDs Only).
Each (type, box) is one task. A box that returns 60 (Google's maximum) is split into 4 and searched again,
down to min_km. State is in SQLite, so a rerun carries on where it stopped.
Speed finds itself: starts at qpm, goes up 10% every 30 s with no refusal, down 20% when Google says slow down (429).
Grid and split helpers come from church_core.py."""
import sqlite3, threading, time, datetime, random
from concurrent.futures import ThreadPoolExecutor, as_completed
from church_core import Stop, split4, search_plan

SEARCH_URL = 'https://places.googleapis.com/v1/places:searchText'

class AutoLimiter:
    def __init__(self, qpm, qpm_max, up_every=30):
        self.qpm, self.max, self.up_every = float(qpm), float(qpm_max), up_every
        self.lock = threading.Lock(); self.next = self.changed = time.monotonic()
        self.last_refusal = self.last_slow = -1e9; self.refusals = 0
    def wait(self):
        with self.lock:
            now = time.monotonic()
            if now - self.changed > self.up_every and now - self.last_refusal > self.up_every and self.qpm < self.max:
                self.qpm = min(self.max, self.qpm * 1.1); self.changed = now      # no refusal lately: a bit faster
            t = max(now, self.next); self.next = t + 60.0 / self.qpm
        d = t - time.monotonic()
        if d > 0: time.sleep(d)
    def slow(self):
        with self.lock:
            now = time.monotonic(); self.refusals += 1; self.last_refusal = now
            if now - self.last_slow > 5:
                self.qpm = max(30.0, self.qpm * 0.8); self.last_slow = self.changed = now   # Google said too fast

def _post(session, lim, key, body):
    hdr = {'X-Goog-Api-Key': key, 'X-Goog-FieldMask': 'places.id,nextPageToken'}   # IDs only = free SKU
    for i in range(12):
        lim.wait()
        try:
            r = session.post(SEARCH_URL, json=body, headers=hdr, timeout=30)
        except Exception:
            time.sleep(min(60, 2 ** i)); continue
        if r.status_code == 200: return r.json()
        if r.status_code == 429:
            lim.slow(); time.sleep(min(60, 2 ** i) + random.random()); continue
        if r.status_code >= 500: time.sleep(min(60, 2 ** i)); continue
        if r.status_code == 400 and 'pageToken' in body: time.sleep(2); continue      # page token not ready yet
        raise Stop(f'{r.status_code}: {r.text[:300]}')
    raise Stop('too many retries')

def search(session, lim, key, typ, s, w, n, e):
    body = {'textQuery': typ.replace('_', ' '), 'pageSize': 20, 'includedType': typ, 'strictTypeFiltering': True,
            'locationRestriction': {'rectangle': {'low': {'latitude': s, 'longitude': w},
                                                  'high': {'latitude': n, 'longitude': e}}}}
    ids, pages = [], 0
    while True:
        j = _post(session, lim, key, body); pages += 1
        ids += [p['id'] for p in j.get('places', [])]
        if not j.get('nextPageToken') or pages >= 3: return ids, pages
        body = dict(body, pageToken=j['nextPageToken'])

def open_db(path):
    db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
    db.execute('pragma journal_mode=wal')
    db.executescript('''
    create table if not exists tasks(id integer primary key, type text, s real, w real, n real, e real, size_km real,
        parent int, status text default 'todo', results int, pages int, error text, updated text,
        unique(type, s, w, n, e));
    create table if not exists places(type text, place_id text, task_id int, primary key(type, place_id));
    ''')
    return db

def add_tasks(db, rects, types, size_km, parent=None):
    rows = [(t, s, w, n, e, size_km, parent) for s, w, n, e in rects for t in types]
    db.executemany('insert or ignore into tasks(type,s,w,n,e,size_km,parent) values(?,?,?,?,?,?,?)', rows)

def run(db, key, qpm=600, qpm_max=6000, workers=64, min_km=0.25, batch=5000, log_secs=60, up_every=30):
    import requests
    session = requests.Session()
    session.mount('https://', requests.adapters.HTTPAdapter(pool_maxsize=workers))
    lim, lock = AutoLimiter(qpm, qpm_max, up_every), threading.Lock()
    if db.in_transaction: db.execute('rollback')        # left open if an earlier run was stopped mid-write
    # boxes that failed for a passing reason (quota, network) go back in the queue; only a 400 (type refused) stays
    db.execute("update tasks set status='todo', error=null where status='error' and error not like '400%'")
    done, t0, last_log, recent = 0, time.time(), time.time(), []
    while True:
        todo = db.execute("select id,type,s,w,n,e,size_km from tasks where status='todo' order by id limit ?", (batch,)).fetchall()
        if not todo: break
        def work(t):
            tid, typ, s, w, n, e, size = t
            try:
                ids, pages = search(session, lim, key, typ, s, w, n, e)
                return t, ids, pages, ''
            except Stop as x:
                if not str(x).startswith('400'): raise           # key, quota or network: stop, rerun carries on
                return t, [], 0, str(x)[:300]                    # a type Google refuses
        ex = ThreadPoolExecutor(workers)
        try:
          for f in as_completed([ex.submit(work, t) for t in todo]):
                t, ids, pages, err = f.result()
                tid, typ, s, w, n, e, size = t
                now = datetime.datetime.utcnow().isoformat()
                with lock:
                    db.execute('begin')
                    # a place keeps the smallest box that found it (children run after their parent)
                    db.executemany('insert into places values(?,?,?) on conflict(type,place_id) do update set task_id=excluded.task_id',
                                   [(typ, i, tid) for i in ids])
                    if err: status = 'error'
                    elif len(ids) >= 60 and size / 2 >= min_km - 1e-9:
                        status = 'split'; add_tasks(db, split4(s, w, n, e), [typ], size / 2, tid)
                    elif len(ids) >= 60: status = 'capped'                # still 60 at the smallest size
                    else: status = 'done'
                    db.execute('update tasks set status=?,results=?,pages=?,error=?,updated=? where id=?',
                               (status, len(ids), pages, err, now, tid))
                    db.execute('commit')
                done += 1; recent.append(time.time())
                if time.time() - last_log >= log_secs:
                    last_log = time.time(); recent = [x for x in recent if x > last_log - 300]
                    per_min = len(recent) / min(300, last_log - t0) * 60
                    left = db.execute("select count(*) from tasks where status='todo'").fetchone()[0]
                    eta = left / per_min / 60 if per_min else 0
                    print(f'{datetime.datetime.now():%H:%M} {done:,} boxes searched, {per_min:,.0f} boxes/min, '
                          f'speed limit {lim.qpm:,.0f} calls/min ({lim.refusals} slow-downs), {left:,} boxes left, '
                          f'time left at least {eta:.1f} h (busy types add boxes as they split)', flush=True)
        except BaseException:
            ex.shutdown(wait=False, cancel_futures=True)   # stop now; unsaved boxes stay 'todo' for the rerun
            raise
        ex.shutdown()
    return done
