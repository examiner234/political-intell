"""Builds kakinada_from_json.ipynb: reads the local news JSON files in Drive directly and keeps only Kakinada district items, unchanged.
Run: python3 build_nb.py"""
import json
from pathlib import Path

SETUP = r'''# 1. Setup: mount Drive, list the JSON files, load the Kakinada place list
from google.colab import drive; drive.mount('/content/drive')
import glob, os, re, json, time, pandas as pd
DRIVE = '/content/drive/MyDrive/political-intell'
OUT = f'{DRIVE}/kakinada_raw'; PART = f'{OUT}/by_file'; os.makedirs(PART, exist_ok=True)
FILES = sorted(f for f in glob.glob(f'{DRIVE}/local_news_20*/**/*.json*', recursive=True)
               if f.endswith(('.json', '.jsonl')) and '/2023_rescan/' not in f and os.path.getsize(f) > 1000)
for f in FILES: print(f'{os.path.getsize(f)/1e9:6.2f} GB  {f[len(DRIVE)+1:]}')
assert FILES, 'No .json / .jsonl found under political-intell/local_news_20xx'

# Kakinada place names as they appear in RES2 (the village/place field). Kakinada district exists only from
# April 2022, so we match by place, not by district name: older items (East Godavari then) are caught too.
P = pd.read_csv('https://raw.githubusercontent.com/examiner234/political-intell/claude/project-thread-i3gd5w/colab/kakinada_from_json/kakinada_places.csv')
SURE = set(P.loc[P['match'] == 'sure', 'name'])
SHARED = set(P.loc[P['match'] != 'sure', 'name'])          # same name exists elsewhere: needs a Kakinada mandal in the text
MANDAL = P.dropna(subset=['mandal']).set_index('name')['mandal'].to_dict()
TE = {'కాకినాడ': 'Kakinada (Urban)', 'పిఠాపురం': 'Pithapuram', 'సామర్లకోట': 'Samalkota', 'పెద్దాపురం': 'Peddapuram',
      'గొల్లప్రోలు': 'Gollaprolu', 'తుని': 'Tuni', 'జగ్గంపేట': 'Jaggampeta', 'పెదపూడి': 'Pedapudi', 'కరప': 'Karapa',
      'ఏలేశ్వరం': 'Yeleswaram', 'శంఖవరం': 'Sankhavaram', 'కోటనందూరు': 'Kotananduru', 'కిర్లంపూడి': 'Kirlampudi',
      'గండేపల్లి': 'Gandepalle', 'రౌతులపూడి': 'Rowthulapudi', 'తాళ్లరేవు': 'Thallarevu', 'తొండంగి': 'Thondangi',
      'కాజులూరు': 'Kajuluru', 'కొత్తపల్లి': 'Kothapalle', 'ప్రత్తిపాడు': 'Prathipadu', 'ఉప్పాడ': 'Kothapalle'}
RX = re.compile('|'.join(TE))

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
                import subprocess, sys; subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'ijson']); import ijson
            src = (o for o in ijson.items(fh, 'item'))
        else:
            src = (json.loads(l) for l in fh if l.strip())
        for obj in src:
            for r in records(obj):
                yield r; n += 1
                if limit and n >= limit: return

def pick(r):                           # -> (rule, mandal) for a Kakinada item, else None
    u = {k.upper(): v for k, v in r.items()}
    place = str(u.get('RES2') or '').strip()
    title = str(u.get('POST_TITLE') or ''); text = title + ' ' + str(u.get('LONG_DESCRIPTION') or '')
    m = RX.search(text.replace('\u200c', ''))
    te = TE[m.group(0)] if m else ''
    if place in SURE: return 'sure', MANDAL.get(place) or te
    if place in SHARED and m: return 'loose: shared place name, text names a Kakinada mandal', MANDAL.get(place) or te
    if not place:
        head = re.split(r'[:\-–]', title, maxsplit=1)[0].strip()
        if head in TE: return 'loose: no place field, title starts with a Kakinada mandal', TE[head]
    return None

def info(r):
    u = {k.upper(): v for k, v in r.items()}
    d = str(u.get('PUBLISH_DATE') or u.get('POST_GMT') or '')
    return str(u.get('POST_ID') or ''), d[:10], str(u.get('RES2') or ''), str(u.get('POST_TITLE') or '')[:120]
print(f'{len(SURE)} sure Kakinada place names, {len(SHARED)} shared names; ready')
'''

TEST = r'''# 2. Small test: first 5,000 news items of the 2025 file (or the smallest file)
main25 = [f for f in FILES if '2025' in os.path.basename(f) and 'missed' not in f]
TEST_FILE = main25[0] if main25 else min(FILES, key=os.path.getsize)
print('testing on:', TEST_FILE[len(DRIVE)+1:])
rows = list(read(TEST_FILE, limit=5000))
print('items read:', len(rows), '| fields in the first item:', list(rows[0])[:25] if rows else 'none')
print('has RES2 (place field):', any('RES2' in map(str.upper, r) for r in rows[:50]))
hits = [(r, pick(r)) for r in rows]; hits = [(r, p) for r, p in hits if p]
print('Kakinada items:', len(hits), '|', pd.Series([p[0] for _, p in hits]).value_counts().to_dict())
for r, p in hits[:5]: print(info(r), p)
'''

FULL = r'''# 3. Full run: every JSON file, item by item. Kakinada items are written unchanged (all fields).
# Each source file is done once (a file already done is skipped, so a restart carries on), then
# everything is joined into one file per year, each post once: political-intell/kakinada_raw/kakinada_YYYY.jsonl
for src in FILES:
    stem = re.sub(r'\W+', '_', src[len(DRIVE)+1:]).strip('_')
    dst, idx = f'{PART}/{stem}.jsonl', f'{PART}/{stem}.index.csv'
    if os.path.exists(idx): print('already done:', stem); continue
    t0 = time.time(); n = k = 0; rows = []
    with open(dst + '.tmp', 'w', encoding='utf-8') as out:
        for r in read(src):
            n += 1; p = pick(r)
            if p:
                out.write(json.dumps(r, ensure_ascii=False, default=str) + '\n'); k += 1
                rows.append((*info(r), p[1], p[0]))
            if n % 500_000 == 0: print(f'  {stem}: {n:,} items read, {k:,} Kakinada, {time.time()-t0:.0f} s')
    os.replace(dst + '.tmp', dst)
    pd.DataFrame(rows, columns=['post_id', 'date', 'res2', 'title', 'mandal', 'rule']).to_csv(idx, index=False)
    print(f'done {stem}: {n:,} items, {k:,} Kakinada, {time.time()-t0:.0f} s')

# join: one file per year, each post once
for f in glob.glob(f'{OUT}/kakinada_*.jsonl'): os.remove(f)
seen, outs, keep = set(), {}, []
for idx in sorted(glob.glob(f'{PART}/*.index.csv')):
    ix = pd.read_csv(idx, dtype=str).fillna('')
    with open(idx.replace('.index.csv', '.jsonl'), encoding='utf-8') as fh:
        for line, (_, row) in zip(fh, ix.iterrows()):
            if row['post_id'] in seen: continue
            seen.add(row['post_id']); y = row['date'][:4] or 'unknown'
            if y not in outs: outs[y] = open(f'{OUT}/kakinada_{y}.jsonl', 'w', encoding='utf-8')
            outs[y].write(line); keep.append(row)
for fh in outs.values(): fh.close()
all_ = pd.DataFrame(keep); all_['year'] = all_['date'].str[:4]
all_.groupby('year').size().rename('items').to_csv(f'{OUT}/count_by_year.csv')
all_.assign(mandal=all_['mandal'].replace('', '(not known)')).groupby(['year', 'mandal']).size().rename('items').to_csv(f'{OUT}/count_by_year_mandal.csv')
all_[all_['rule'] != 'sure'].to_csv(f'{OUT}/review_loose_matches.csv', index=False)
print('Kakinada items, each post once:', len(all_))
print(all_.groupby('year').size().to_string())
print('loose matches to review:', int((all_['rule'] != 'sure').sum()), '-> kakinada_raw/review_loose_matches.csv')
'''

cells = [
    {"cell_type": "markdown", "metadata": {}, "source": "# Kakinada news straight from the JSON files\n"
     "Reads the local news JSON files in Drive (political-intell/local_news_20xx, all years and the missed files; 2023_rescan left out) item by item and keeps only Kakinada district items, with all their fields unchanged.\n\n"
     "Matched by the place field (RES2) against Kakinada places, so items from before April 2022 (East Godavari then) are caught too. Shared place names count only when the text names a Kakinada mandal; those go in a review list.\n\n"
     "Run cell 1, then the small test (cell 2). If it looks right, run cell 3. Output: Drive political-intell/kakinada_raw/ (kakinada_YYYY.jsonl, counts by year and mandal, review list). The source files are only read."},
    {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": SETUP},
    {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": TEST},
    {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": FULL},
]
nb = {"cells": cells, "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3"}, "colab": {"provenance": []}},
      "nbformat": 4, "nbformat_minor": 5}
Path(__file__).with_name('kakinada_from_json.ipynb').write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding='utf-8')
print('written')
