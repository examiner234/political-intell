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
SRC = [f for f in ALL if f not in dict(SKIPPED)]
HEAD = {f: list(pd.read_csv(f, nrows=0).columns) for f in SRC}
for f in SRC: print(f'{size(f)/1e9:6.2f} GB  {"missed " if "_missed_" in f else "main   "} {f[len(DRIVE)+1:]}  ({len(HEAD[f])} columns)')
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
print('testing on:', TEST_FILE[len(DRIVE)+1:])
t = pd.read_csv(TEST_FILE, nrows=10_000, dtype=str)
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
o.head(3)
'''

FULL = r'''# 4. Full run: every file -> one Parquet file in Drive/political-intell/local_news_parquet
# Reads in parts of 200,000 rows, writes to Colab's own disk first, then copies to Drive.
# A file that is already done is skipped, and so is an empty file. The raw CSV files are only read.
# csv_bytes_a_row is about 1,800 for a normal file; far off means the file may be cut short.
CHUNK = 200_000
report = []
for src in SRC:
    name = os.path.basename(src).replace('_all_fields.csv', '') + '.parquet'
    dst = f'{OUT}/{name}'
    if os.path.exists(dst):
        print('already done, skipped:', name); continue
    tmp = f'{LOCAL}/{name}'; writer = None; n_in = n_out = 0; cats = []; t0 = time.time()
    for i, part in enumerate(pd.read_csv(src, dtype=str, chunksize=CHUNK)):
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
    b = os.path.getsize(src) / max(n_in, 1)
    report.append({'file': name, 'rows_in': n_in, 'rows_out': n_out, 'rows_in_drive_file': check,
                   'csv_gb': round(os.path.getsize(src)/1e9, 2), 'parquet_gb': round(os.path.getsize(dst)/1e9, 3),
                   'csv_bytes_a_row': round(b), 'lacks': ', '.join(missing(HEAD[src])), 'check': 'ok' if 1000 < b < 3000 else 'look: rows vs size is unusual'})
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
print(con.sql(f"select count(*) rows, count(distinct article_id) ids, min(date) first_day, max(date) last_day from read_parquet({P})"))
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
