import json
def md(s): return {"cell_type":"markdown","metadata":{},"source":s}
def code(s): return {"cell_type":"code","metadata":{},"execution_count":None,"outputs":[],"source":s}
cells=[
md("""# Settle place names left to review (local news data, 2026)
Uses the full 2026 file in your Drive (political-intell/local_news_2026). For each of the ~3,000 place names we could not place yet, it looks at:
1. state-like columns of the file (language, edition, etc.): learned from names already placed,
2. the reporters who post under that name, and where else they post,
3. district names written in the items' Telugu or Tamil text.

Run cell 1, then the small test (cell 2), then the full run (cell 3). Output goes to Drive: political-intell/local_news_locations/."""),
code("""# 1. Setup
from google.colab import drive; drive.mount('/content/drive')
import glob, os, sys, urllib.request, pandas as pd
DRIVE = '/content/drive/MyDrive/political-intell'
files = glob.glob(f'{DRIVE}/local_news_2026/*_2026_all_fields.csv')
assert files, 'CSV not found in political-intell/local_news_2026'
SRC = files[0]
OUT = f'{DRIVE}/local_news_locations'; os.makedirs(OUT, exist_ok=True)
RAW = 'https://raw.githubusercontent.com/examiner234/political-intell/claude/project-thread-xz27uo/local_news_locations/'
urllib.request.urlretrieve(RAW + 'resolve_core.py', 'resolve_core.py'); sys.path.insert(0, '.')
import importlib, resolve_core; importlib.reload(resolve_core); from resolve_core import *
loc = pd.read_csv(RAW + 'location_state_district.csv')
cand = pd.read_csv(RAW + 'review_candidates.csv')
REVIEW = loc.loc[loc['district'].isna(), 'name']
print(f'file {os.path.getsize(SRC)/1e9:.1f} GB; {len(loc)} names, {len(REVIEW)} to review')"""),
code("""# 2. Small test on the first 100,000 rows: columns used, and a first result
test = pd.read_csv(SRC, nrows=100_000, dtype=str)
print('columns:', list(test.columns))
SIGNAL_COLS = [c for c in test.columns if any(w in c.upper() for w in SIGNAL_WORDS) and test[c].nunique() < 500]
print('state-like columns used:', SIGNAL_COLS)
for c in SIGNAL_COLS: print(c, test[c].value_counts(dropna=False).head(8).to_dict())
need = [c for c in ['RES2','WRITER_NAME','POST_TITLE','LONG_DESCRIPTION'] if c in test.columns]
print('other columns used:', need)
C = Counts(REVIEW); C.add(test[need + SIGNAL_COLS], SIGNAL_COLS)
out, purity = resolve(C, loc, cand, SIGNAL_COLS)
print('how well each column tells the state:', {k: round(v, 2) for k, v in purity.items()})
print('settled in test:', (out['match_method'].fillna('').str.contains('full data')).sum(), 'of', len(REVIEW))
out[out['match_method'].fillna('').str.contains('full data')][['name','state','district','confidence','evidence']].head(15)"""),
code("""# 3. Full run (reads the whole file in parts; about 10-20 minutes)
C = Counts(REVIEW)
for i, part in enumerate(pd.read_csv(SRC, usecols=need + SIGNAL_COLS, dtype=str, chunksize=200_000)):
    C.add(part, SIGNAL_COLS)
    if i % 5 == 0: print('rows read:', (i + 1) * 200_000)
out, purity = resolve(C, loc, cand, SIGNAL_COLS)
print('how well each column tells the state:', {k: round(v, 2) for k, v in purity.items()})
done = out['match_method'].fillna('').str.contains('full data')
print('settled now:', done.sum(), 'of', len(REVIEW), '| still to review:', out['district'].isna().sum())

out.to_csv(f'{OUT}/location_state_district_v2.csv', index=False)
out[out['district'].isna()].to_csv(f'{OUT}/to_review_v2.csv', index=False)
posts = pd.Series(C.n, name='posts_2026_full')
cnt = out.set_index('name').join(posts).groupby(['state','district'], dropna=False)['posts_2026_full'].sum().reset_index()
cnt.sort_values(['state','posts_2026_full'], ascending=[True, False]).to_csv(f'{OUT}/district_counts_2026.csv', index=False)
print('saved to Drive: political-intell/local_news_locations/')
out[done][['name','state','district','confidence','evidence']].head(20)"""),
]
nb={"cells":cells,"metadata":{"kernelspec":{"name":"python3","display_name":"Python 3"},"colab":{"provenance":[]}},"nbformat":4,"nbformat_minor":5}
json.dump(nb,open('resolve_places_2026.ipynb','w'),ensure_ascii=False,indent=1)
