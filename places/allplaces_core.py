"""All place types over a big area, IDs only (free Text Search Essentials IDs Only).
Each (type, box) is one task. A box that returns 60 (Google's maximum) is split into 4 and searched again,
down to min_km. State is in SQLite, so a rerun carries on where it stopped.
Search, retry, split and grid helpers come from church_core.py."""
import sqlite3, threading, time, datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from church_core import RateLimiter, Stop, search_rect, split4, search_plan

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

def run(db, key, qpm=500, workers=16, min_km=0.25, batch=2000, log_every=2000):
    import requests
    session = requests.Session()
    session.mount('https://', requests.adapters.HTTPAdapter(pool_maxsize=workers))
    limiter, lock = RateLimiter(qpm), threading.Lock()
    if db.in_transaction: db.execute('rollback')        # left open if an earlier run was stopped mid-write
    # boxes that failed for a passing reason (quota, network) go back in the queue; only a 400 (type refused) stays
    db.execute("update tasks set status='todo', error=null where status='error' and error not like '400%'")
    done, t0 = 0, time.time()
    while True:
        todo = db.execute("select id,type,s,w,n,e,size_km from tasks where status='todo' order by id limit ?", (batch,)).fetchall()
        if not todo: break
        def work(t):
            tid, typ, s, w, n, e, size = t
            try:
                ids, pages = search_rect(session, limiter, key, typ.replace('_', ' '), typ, s, w, n, e)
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
                done += 1
                if log_every and done % log_every == 0:
                    left = db.execute("select count(*) from tasks where status='todo'").fetchone()[0]
                    print(f'{done:,} searches, {left:,} boxes left, {done / (time.time() - t0) * 60:,.0f}/min', flush=True)
        except BaseException:
            ex.shutdown(wait=False, cancel_futures=True)   # stop now; unsaved boxes stay 'todo' for the rerun
            raise
        ex.shutdown()
    return done
