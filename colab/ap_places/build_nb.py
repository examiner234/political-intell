"""Builds district_news_from_json.ipynb: AP place matcher (ap_matcher.py + ap_places.csv) run over the local news JSON files,
keeping one district's items unchanged. Run: python3 build_nb.py"""
import json
from pathlib import Path

SETUP = r'''# 1. Setup. Change DISTRICT to any AP district (names as in LGD, e.g. 'Guntur', 'East Godavari', 'Dr. B.R. Ambedkar Konaseema')
DISTRICT = 'Kakinada'
from google.colab import drive; drive.mount('/content/drive')
import glob, os, re, json, time, urllib.request, sys, pandas as pd
DRIVE = '/content/drive/MyDrive/political-intell'
OUT = f'{DRIVE}/district_news/{re.sub(r"\W+", "_", DISTRICT).strip("_").lower()}'; PART = f'{OUT}/by_file'; os.makedirs(PART, exist_ok=True)
RAW = 'https://raw.githubusercontent.com/examiner234/political-intell/claude/project-thread-i3gd5w/colab/ap_places/'
for f in ['ap_matcher.py', 'ap_places.csv', 'ap_mandal_periods.csv']: urllib.request.urlretrieve(RAW + f, f'/content/{f}')
sys.path.insert(0, '/content'); from ap_matcher import APMatcher
M = APMatcher('/content/ap_places.csv', '/content/ap_mandal_periods.csv')
assert DISTRICT in {r['district'] for rs in M.en.values() for r in rs}, 'DISTRICT not found: use the LGD name'
FILES = sorted(f for f in glob.glob(f'{DRIVE}/local_news_20*/**/*.json*', recursive=True)
               if f.endswith(('.json', '.jsonl')) and '/2023_rescan/' not in f and os.path.getsize(f) > 1000)
for f in FILES: print(f'{os.path.getsize(f)/1e9:6.2f} GB  {f[len(DRIVE)+1:]}')
assert FILES, 'No .json / .jsonl found under political-intell/local_news_20xx'

def records(obj):                      # the post records in one JSON value, however they are nested
    if isinstance(obj, dict):
        if any(k.upper() == 'POST_ID' for k in obj): yield obj; return
        for v in obj.values(): yield from records(v)
    elif isinstance(obj, list):
        for v in obj: yield from records(v)

def read(path, limit=None):            # streams one file: JSON lines, or one big JSON list (read with ijson)
    n = 0
    with open(path, 'rb') as fh:
        first = fh.read(1000).lstrip()[:1]; fh.seek(0)
        if first == b'[':
            try: import ijson
            except ImportError:
                import subprocess; subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'ijson']); import ijson
            src = ijson.items(fh, 'item')
        else:
            src = (json.loads(l) for l in fh if l.strip())
        for obj in src:
            for r in records(obj):
                yield r; n += 1
                if limit and n >= limit: return

def post_id(r): return str(next((v for k, v in r.items() if k.upper() == 'POST_ID'), ''))
def title(r): return str(next((v for k, v in r.items() if k.upper() == 'POST_TITLE'), ''))[:120]
def mine(t):                           # sure item of DISTRICT / to review (DISTRICT among its possible places) / other
    if t['district_now'] == DISTRICT: return 'review' if t['review'] else 'keep'
    if t['review'] and f', {DISTRICT})' in t['candidates']: return 'review'
    return ''
print(f'{DISTRICT}: ready')
'''

TEST = r'''# 2. Small test: first 5,000 items of the 2025 file (or the smallest file)
main25 = [f for f in FILES if '2025' in os.path.basename(f) and 'missed' not in f]
TEST_FILE = main25[0] if main25 else min(FILES, key=os.path.getsize)
print('testing on:', TEST_FILE[len(DRIVE)+1:])
rows = list(read(TEST_FILE, limit=5000))
print('items read:', len(rows), '| fields:', list(rows[0])[:20] if rows else 'none')
T = pd.DataFrame([M.match(r) for r in rows]); T['title'] = [title(r) for r in rows]
print('placed in AP:', int((T.district_now != '').sum()), '| to review:', int(T.review.sum()))
print('top AP districts:', T.district_now[T.district_now != ''].value_counts().head(8).to_dict())
T['mine'] = [mine(t) for t in T.to_dict('records')]
print(f'{DISTRICT}: sure', int((T.mine == 'keep').sum()), '| review', int((T.mine == 'review').sum()))
T[T.mine != ''][['date', 'res2', 'title', 'place', 'mandal', 'district_at_date', 'rule', 'confidence']].head(5)
'''

FULL = r'''# 3. Full run: every JSON file, item by item. DISTRICT items are written unchanged (all fields); their place tags
# (LGD codes, mandal, district then and now, rule) go in a table beside them. A file already done is skipped, so a
# restart carries on. Then joined: one file per year, each post once.
for src in FILES:
    stem = re.sub(r'\W+', '_', src[len(DRIVE)+1:]).strip('_')
    dst, idx = f'{PART}/{stem}.jsonl', f'{PART}/{stem}.tags.csv'
    if os.path.exists(idx): print('already done:', stem); continue
    t0 = time.time(); n = k = 0; tags = []
    with open(dst + '.tmp', 'w', encoding='utf-8') as out:
        for r in read(src):
            n += 1; t = M.match(r); w = mine(t)
            if w:
                out.write(json.dumps(r, ensure_ascii=False, default=str) + '\n'); k += 1
                tags.append({'post_id': post_id(r), 'title': title(r), 'status': w, **t})
            if n % 500_000 == 0: print(f'  {stem}: {n:,} items read, {k:,} kept, {time.time()-t0:.0f} s')
    os.replace(dst + '.tmp', dst)
    pd.DataFrame(tags, columns=['post_id', 'title', 'status', *M.match({}).keys()]).to_csv(idx, index=False)
    print(f'done {stem}: {n:,} items, {k:,} kept, {time.time()-t0:.0f} s')

for f in glob.glob(f'{OUT}/*_20*.jsonl') + glob.glob(f'{OUT}/*_unknown.jsonl'): os.remove(f)
seen, outs, keep = set(), {}, []
name = os.path.basename(OUT)
for idx in sorted(glob.glob(f'{PART}/*.tags.csv')):
    ix = pd.read_csv(idx, dtype=str).fillna('')
    with open(idx.replace('.tags.csv', '.jsonl'), encoding='utf-8') as fh:
        for line, row in zip(fh, ix.to_dict('records')):
            if row['post_id'] in seen: continue
            seen.add(row['post_id']); keep.append(row)
            y = row['date'][:4] or 'unknown'; key = (y, row['status'])
            if key not in outs: outs[key] = open(f'{OUT}/{name}_{y}{"_review" if row["status"] == "review" else ""}.jsonl', 'w', encoding='utf-8')
            outs[key].write(line)
for fh in outs.values(): fh.close()
A = pd.DataFrame(keep); A['year'] = A['date'].str[:4]
A.to_csv(f'{OUT}/tags.csv', index=False)
S = A[A.status == 'keep']
S.groupby('year').size().rename('items').to_csv(f'{OUT}/count_by_year.csv')
S.assign(mandal=S['mandal'].replace('', '(district only)')).groupby(['year', 'mandal']).size().rename('items').to_csv(f'{OUT}/count_by_year_mandal.csv')
A[A.status == 'review'].to_csv(f'{OUT}/review.csv', index=False)
print(f'{DISTRICT}: {len(S):,} sure items, {int((A.status == "review").sum()):,} to review (each post once)')
print(S.groupby('year').size().to_string())
print('saved in', OUT[len(DRIVE)+1:])
'''

cells = [
    {"cell_type": "markdown", "metadata": {}, "source": "# One AP district's news straight from the JSON files (AP place matcher)\n"
     "Reads every local news JSON file in Drive (political-intell/local_news_20xx, all years and missed files; 2023_rescan left out) item by item. "
     "Each item gets AP place tags with LGD codes from the place field (RES2), the title's dateline and Telugu mandal/district names in the text, no AI. "
     "Items of the district you set are written unchanged; the district at the item's date is kept too (Kakinada was East Godavari before April 2022).\n\n"
     "Same-name places the text can't settle go to review.csv. Set DISTRICT in cell 1 (default Kakinada), run cell 1, the small test (cell 2), then cell 3.\n\n"
     "Output: Drive political-intell/district_news/<district>/ (one file per year, tags.csv, counts by year and mandal, review.csv). The source files are only read."},
    {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": SETUP},
    {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": TEST},
    {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": FULL},
]
nb = {"cells": cells, "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3"}, "colab": {"provenance": []}},
      "nbformat": 4, "nbformat_minor": 5}
Path(__file__).with_name('district_news_from_json.ipynb').write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding='utf-8')
print('written')
