"""Builds local_news_parquet.ipynb: local news CSV files in Drive -> Parquet with only the needed columns.
Run: python3 build_nb.py  (writes the notebook next to this file)."""
import json
from pathlib import Path

SETUP = r'''# 1. Setup: mount Drive, find the raw files (they are only read, never changed)
from google.colab import drive; drive.mount('/content/drive')
import glob, os, re, json, hashlib, shutil, time
import pandas as pd, pyarrow as pa, pyarrow.parquet as pq
DRIVE = '/content/drive/MyDrive/political-intell'
OUT = f'{DRIVE}/local_news_parquet'; os.makedirs(OUT, exist_ok=True)
LOCAL = '/content/parquet_tmp'; os.makedirs(LOCAL, exist_ok=True)
ALL = sorted(glob.glob(f'{DRIVE}/local_news_20*/**/*_all_fields.csv', recursive=True))
size = os.path.getsize
SKIPPED = [(f, 'empty or not synced yet') for f in ALL if size(f) < 1000]
# A "_missed_all_fields.csv" with exactly the same size as its main file is a copy: skip it.
for f in ALL:
    main = f.replace('_missed_all_fields.csv', '_all_fields.csv')
    if f != main and os.path.exists(main) and size(f) == size(main):
        SKIPPED.append((f, 'same size as the main file, a copy'))
SRC = [f for f in ALL if f not in dict(SKIPPED) and '/2023_rescan/' not in f]   # 2023_rescan left out for now

# "missed" CSVs lack 7 columns (RES2 village name, CITY_ID ...). Their folder also holds the raw JSONL.
# Read a missed file from its JSONL when the JSONL has RES2; otherwise keep the CSV.
def records(obj):                      # finds the post records in one JSON line, however they are nested
    if isinstance(obj, dict):
        if any(k.upper() == 'POST_ID' for k in obj): yield obj; return
        for v in obj.values(): yield from records(v)
    elif isinstance(obj, list):
        for v in obj: yield from records(v)

def flat(r):                           # same column names as the CSV; nested values kept as JSON text
    return {k.upper(): None if v is None else json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v)
            for k, v in r.items()}

def read_jsonl(path, chunksize=None, nrows=None):
    rows, n, bad = [], 0, 0
    with open(path, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            line = line.strip()
            if not line: continue
            try: obj = json.loads(line)
            except Exception: bad += 1; continue
            for r in records(obj):
                rows.append(flat(r)); n += 1
                if chunksize and len(rows) >= chunksize: yield pd.DataFrame(rows, dtype=str); rows = []
                if nrows and n >= nrows: break
            if nrows and n >= nrows: break
    if rows: yield pd.DataFrame(rows, dtype=str)
    if bad: print(f'  {bad} lines that are not JSON skipped in {os.path.basename(path)}')

JSONL = {}                             # missed CSV -> its JSONL, only when the JSONL has RES2
for f in SRC:
    if '_missed_' not in f: continue
    js = glob.glob(f'{os.path.dirname(f)}/*_raw.jsonl')
    if len(js) != 1 or size(js[0]) < 1000: print('no JSONL, CSV kept:', f[len(DRIVE)+1:]); continue
    with open(js[0], encoding='utf-8', errors='replace') as fh: first = json.loads(fh.readline())
    peek = next(read_jsonl(js[0], nrows=500), pd.DataFrame())
    has = [c for c in ['RES1', 'RES2', 'CITY_ID'] if c in peek.columns and peek[c].notna().any()]
    print(f'{js[0][len(DRIVE)+1:]}: first line keys {list(first)[:12]} | {len(peek.columns)} columns | has {has or "none of RES1, RES2, CITY_ID"}')
    if 'RES2' in has: JSONL[f] = js[0]
    else: print('  RES2 not in JSONL, CSV kept')

def parts(src, chunksize=None, nrows=None):   # the rows of one source file, from JSONL or CSV
    if src in JSONL: yield from read_jsonl(JSONL[src], chunksize, nrows); return
    if chunksize: yield from pd.read_csv(src, dtype=str, chunksize=chunksize)
    else: yield pd.read_csv(src, dtype=str, nrows=nrows)

HEAD = {f: list(next(parts(f, nrows=500)).columns) if f in JSONL else list(pd.read_csv(f, nrows=0).columns) for f in SRC}
for f in SRC:
    kind = 'missed ' if '_missed_' in f else 'main   '
    via = ' from JSONL' if f in JSONL else ''
    print(f'{size(JSONL.get(f, f))/1e9:6.2f} GB  {kind} {f[len(DRIVE)+1:]}{via}  ({len(HEAD[f])} columns)')
for f, why in SKIPPED: print(f'  skipped ({why}): {f[len(DRIVE)+1:]}')
assert SRC, 'No non-empty *_all_fields.csv found under political-intell/local_news_20xx'
'''

TRANSFORM = r'''# 2. What we keep (the storage plan): 20 columns out of 50
IMG_HOST = 'https://duvjxfhv85d8p.cloudfront.net/'   # same for every photo, so we store only the rest
ZW = re.compile('[\u200b\ufeff]')                    # invisible marks; \u200c (ZWNJ) is kept, Telugu needs it

def votes(s):
    try: v = json.loads(s)
    except Exception: v = {}
    return v.get('claps', 0), v.get('slaps', 0), v.get('comts', 0)

def short_img(u):
    u = '' if pd.isna(u) else str(u)
    return u[len(IMG_HOST):] if u.startswith(IMG_HOST) else u

def num(s):
    return pd.to_numeric(s, errors='coerce').fillna(0).astype('int32')

# Raw columns we read. Some files (the "missed" ones) have fewer columns: missing ones are treated as empty.
NEEDED = ['POST_ID', 'POST_GMT', 'PUBLISH_DATE', 'POST_TITLE', 'LONG_DESCRIPTION', 'NORMAL_IMG_URL', 'FULL_IMG_URL',
          'VIDEO_URL', 'POST_TYPE', 'RES2', 'WRITER_NAME', 'CATEGORY_ID', 'CATEGORY_NAME', 'LANGUAGE_ID', 'CITY_ID',
          'OPTION_A_VOTES', 'WHATSAPP_SHARE_COUNT']

def missing(cols):
    return [c for c in NEEDED if c not in cols]

def fill(df):
    for c in missing(df.columns): df[c] = pd.NA
    return df

def transform(df):
    df = fill(df.copy())
    o = pd.DataFrame()
    o['post_id'] = pd.to_numeric(df['POST_ID'], errors='coerce').astype('Int64')
    o['published_at'] = pd.to_datetime(df['POST_GMT'], errors='coerce')
    o['date'] = pd.to_datetime(df['PUBLISH_DATE'], errors='coerce').dt.date
    o['article_id'] = 'LN-' + df['PUBLISH_DATE'].fillna('').str.replace('-', '', regex=False) + '-' + df['POST_ID'].fillna('')
    o['title_te'] = df['POST_TITLE'].fillna('').map(lambda s: ZW.sub('', s).strip())
    o['text_te'] = df['LONG_DESCRIPTION'].fillna('').map(lambda s: ZW.sub('', s).strip())
    o['img_path'] = df['NORMAL_IMG_URL'].map(short_img)
    full = df['FULL_IMG_URL'].map(short_img)
    o['img_full_path'] = full.where(full != o['img_path'], '')   # only when different from the normal photo
    o['video_url'] = df['VIDEO_URL'].fillna('')
    o['post_type'] = df['POST_TYPE'].fillna('')
    o['desk_place'] = df['RES2'].fillna('')
    o['writer'] = df['WRITER_NAME'].fillna('').str.replace(r'^by\s+', '', regex=True)
    o['category_id'] = num(df['CATEGORY_ID']).astype('int16')
    o['language_id'] = num(df['LANGUAGE_ID']).astype('int16')
    o['city_id'] = num(df['CITY_ID'])
    v = df['OPTION_A_VOTES'].fillna('{}').map(votes)
    o['likes'] = v.map(lambda x: x[0]).astype('int32')
    o['dislikes'] = v.map(lambda x: x[1]).astype('int32')
    o['comments'] = v.map(lambda x: x[2]).astype('int32')
    o['shares'] = num(df['WHATSAPP_SHARE_COUNT'])
    o['text_hash'] = o['text_te'].map(lambda s: hashlib.md5(re.sub(r'\s+', ' ', s).encode()).hexdigest()[:16])
    return o

def categories(df):
    df = fill(df.copy())
    return df.groupby(['CATEGORY_ID', 'CATEGORY_NAME'], dropna=False).size()
for f in SRC:
    m = missing(HEAD[f])
    if m: print('lacks', m, 'in', f[len(DRIVE)+1:])
print('ready')
'''

TEST = r'''# 3. Small test: first 10,000 rows of the smallest file (about a minute)
TEST_FILE = min(SRC, key=os.path.getsize)
print('testing on:', TEST_FILE[len(DRIVE)+1:], '(from JSONL)' if TEST_FILE in JSONL else '')
t = next(parts(TEST_FILE, nrows=10_000))
print('raw columns:', len(t.columns))
print('needed columns this file lacks (kept as empty):', missing(t.columns) or 'none')
empty = [c for c in t.columns if t[c].isna().all()]
same = [c for c in t.columns if c not in empty and t[c].nunique(dropna=False) == 1]
print(f'empty in these rows ({len(empty)}):', empty)
print(f'one value in these rows ({len(same)}):', same)
o = transform(t)
pq.write_table(pa.Table.from_pandas(o, preserve_index=False), f'{LOCAL}/test.parquet', compression='zstd')
pq_b = os.path.getsize(f'{LOCAL}/test.parquet')
print(f'rows in {len(t):,} | rows out {len(o):,} | Parquet {pq_b/len(o):.0f} bytes a row')
print('duplicate texts in the test:', int(o['text_hash'].duplicated().sum()))
print('rows with a village name (desk_place):', int((o['desk_place'] != '').sum()))
o.head(3)
'''

FULL = r'''# 4. Full run: every file -> one Parquet file in Drive/political-intell/local_news_parquet
# Reads in parts of 200,000 rows, writes to Colab's own disk first, then copies to Drive.
# A file that is already done is skipped, and so is an empty file. The raw CSV files are only read.
# raw_bytes_a_row is about 1,800 for a normal CSV; far off means the file may be cut short.
# Missed files read from JSONL get their own name (..._missed_jsonl.parquet); an older CSV-made
# missed Parquet is moved to local_news_parquet/replaced/ so no post is counted twice.
CHUNK = 200_000
report = []
def year_name(src):                    # output name starts at the year: 2025, 2025_missed
    b = os.path.basename(src).replace('_all_fields.csv', '')
    return re.sub(r'^.*?(?=(19|20)\d\d(_|$))', '', b)
def set_aside(path, to):
    if os.path.exists(path): os.makedirs(os.path.dirname(to), exist_ok=True); shutil.move(path, to); print('moved', os.path.basename(path), '->', to[len(DRIVE)+1:])
for src in SRC:
    base = year_name(src); old = os.path.basename(src).replace('_all_fields.csv', '')
    name = base + ('_jsonl' if src in JSONL else '') + '.parquet'
    dst = f'{OUT}/{name}'
    for stem in {old, base}:           # outputs made earlier from the same file
        if f'{stem}.parquet' == name: continue
        if src in JSONL:
            set_aside(f'{OUT}/{stem}.parquet', f'{OUT}/replaced/{stem}.parquet')
            set_aside(f'{OUT}/{stem}_categories.csv', f'{OUT}/replaced/{stem}_categories.csv')
        elif not os.path.exists(dst):
            set_aside(f'{OUT}/{stem}.parquet', dst)
            set_aside(f'{OUT}/{stem}_categories.csv', f'{OUT}/{base}_categories.csv')
    if os.path.exists(dst):
        print('already done, skipped:', name); continue
    tmp = f'{LOCAL}/{name}'; writer = None; n_in = n_out = 0; cats = []; t0 = time.time()
    for i, part in enumerate(parts(src, chunksize=CHUNK)):
        o = transform(part); table = pa.Table.from_pandas(o, preserve_index=False)
        if writer is None: writer = pq.ParquetWriter(tmp, table.schema, compression='zstd')
        writer.write_table(table.cast(writer.schema))
        n_in += len(part); n_out += len(o); cats.append(categories(part))
        if i % 5 == 0: print(f'  {name}: {n_in:,} rows, {time.time()-t0:.0f} s')
    writer.close()
    shutil.copy(tmp, dst); os.remove(tmp)
    check = pq.ParquetFile(dst).metadata.num_rows
    c = pd.concat(cats).groupby(level=[0, 1]).sum().rename('items').reset_index()
    c.to_csv(f'{OUT}/{name[:-8]}_categories.csv', index=False)
    raw = JSONL.get(src, src); b = os.path.getsize(raw) / max(n_in, 1)
    report.append({'file': name, 'from': 'JSONL' if src in JSONL else 'CSV', 'rows_in': n_in, 'rows_out': n_out, 'rows_in_drive_file': check,
                   'raw_gb': round(os.path.getsize(raw)/1e9, 2), 'parquet_gb': round(os.path.getsize(dst)/1e9, 3),
                   'raw_bytes_a_row': round(b), 'lacks': ', '.join(missing(HEAD[src])),
                   'check': 'JSONL, no size check' if src in JSONL else 'ok' if 1000 < b < 3000 else 'look: rows vs size is unusual'})
    print('done:', report[-1])
for f, why in SKIPPED: print(f'skipped ({why}):', f[len(DRIVE)+1:])
pd.DataFrame(report)
'''

DUCK = r'''# 5. Look at the Parquet files with DuckDB (no database needed)
try: import duckdb
except ImportError:
    import subprocess, sys; subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'duckdb']); import duckdb
con = duckdb.connect()
P = f"'{OUT}/*.parquet'"
print(con.sql(f"select count(*) n_rows, count(distinct article_id) n_ids, min(date) first_day, max(date) last_day from read_parquet({P})"))
print(con.sql(f"select year(date) y, count(*) items from read_parquet({P}) group by 1 order by 1"))
print(con.sql(f"select desk_place, count(*) items from read_parquet({P}) group by 1 order by 2 desc limit 20"))
# main and "missed" files can hold the same post: count it once by post_id
print(con.sql(f"select count(*) rows_all_files, count(distinct post_id) posts_once from read_parquet({P})"))
print(con.sql(f"select count(*) - count(distinct text_hash) same_text_again from read_parquet({P})"))
con.sql(f"create or replace view news as select * from read_parquet({P}) qualify row_number() over (partition by post_id order by published_at) = 1")
print('use the view "news" for analysis: each post once')
'''

cells = [
    {"cell_type": "markdown", "metadata": {}, "source": "# Local news data to Parquet\n"
     "Turns the big local news CSV files in Drive (political-intell/local_news_2025, local_news_2026, ...) into small Parquet files with only the columns we need, so analysis in Colab with DuckDB is fast.\n\n"
     "\"Missed\" files are read from their raw JSONL when it has the village name (RES2); cell 1 prints which.\n\n"
     "Run cell 1, cell 2, then the small test (cell 3). If the test looks right, run the full run (cell 4), then cell 5 to look at the result.\n\n"
     "Output: Drive political-intell/local_news_parquet/ (one .parquet file per raw file, plus a categories list). The raw files are never changed or deleted."},
    {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": SETUP},
    {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": TRANSFORM},
    {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": TEST},
    {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": FULL},
    {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": DUCK},
]
nb = {"cells": cells, "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3"}, "colab": {"provenance": []}},
      "nbformat": 4, "nbformat_minor": 5}
Path(__file__).with_name('local_news_parquet.ipynb').write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding='utf-8')
print('written')
