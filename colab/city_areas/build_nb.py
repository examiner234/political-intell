import json
cells = []
def md(s): cells.append({"cell_type":"markdown","metadata":{},"source":s})
def code(s): cells.append({"cell_type":"code","metadata":{},"execution_count":None,"outputs":[],"source":s})

md("""# City areas to wards: Kakinada City and Gajuwaka (test)
Builds a place-name table (area name -> part, ward, assembly seat) from the polling-station part lists that the district websites publish, then checks how many Kakinada 2026 local news items it can place.

Only part numbers, area names, ward numbers and section (street / colony) names are kept. **No voter names or personal details are saved:** only page 1 of a roll is read, and the PDF is deleted right after.

Run cell 1 first (small test). It saves raw listings to Drive: `political-intell/city_areas/`.""")

code(r'''# 1. Small test: read 2 listing pages from each district website and show what is there
!pip -q install pymupdf
import re, os, json, time, requests, pandas as pd
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from google.colab import drive; drive.mount('/content/drive')
OUT = '/content/drive/MyDrive/political-intell/city_areas'
os.makedirs(f'{OUT}/raw_listing', exist_ok=True)
SITES = {'visakhapatnam': 'https://visakhapatnam.ap.gov.in/documents/',
         'kakinada': 'https://kakinada.ap.gov.in/documents/'}
H = {'User-Agent': 'Mozilla/5.0 (research script)'}

def listing(site, page):
    base = SITES[site]
    url = base if page == 1 else f'{base}page/{page}/'
    r = requests.get(url, headers=H, timeout=60)
    open(f'{OUT}/raw_listing/{site}_{page}.html', 'w').write(r.text)   # raw first
    soup = BeautifulSoup(r.text, 'html.parser')
    rows = []
    for tr in soup.select('tr'):
        tds = tr.find_all('td')
        if not tds: continue
        a = tr.find('a', href=re.compile(r'\.pdf|uploads', re.I))
        rows.append({'site': site, 'page': page, 'title': tds[0].get_text(' ', strip=True),
                     'cells': ' | '.join(td.get_text(' ', strip=True) for td in tds),
                     'pdf': urljoin(url, a['href']) if a else ''})
    return r.status_code, rows

for site in SITES:
    for p in [1, 270]:
        code_, rows = listing(site, p)
        print(site, 'page', p, 'HTTP', code_, 'rows', len(rows))
        for x in rows[:5]: print('   ', x['title'][:90], '|', x['pdf'][-60:])
''')

md("""If cell 1 shows titles like `విశాఖపట్నం -1, 51-అఫీషియల్ కోలనీ, వార్డు నెం.20` with a PDF link, run cell 2. It walks every listing page (about 1 second per page) and saves all titles. Re-running skips pages already saved.""")

code(r'''# 2. All listing pages -> one table of titles (raw), then parse part no, area, ward
import glob
def all_pages(site, max_pages=2000):
    rows, empty = [], 0
    for p in range(1, max_pages + 1):
        f = f'{OUT}/raw_listing/{site}_{p}.html'
        if os.path.exists(f):
            soup = BeautifulSoup(open(f).read(), 'html.parser')
            got = [{'site': site, 'page': p, 'title': tr.find_all('td')[0].get_text(' ', strip=True),
                    'pdf': (lambda a: urljoin(SITES[site], a['href']) if a else '')(tr.find('a', href=re.compile(r'\.pdf|uploads', re.I)))}
                   for tr in soup.select('tr') if tr.find_all('td')]
        else:
            try: _, got = listing(site, p)
            except Exception as e: print('page', p, e); got = []
            time.sleep(1)
        if not got:
            empty += 1
            if empty >= 2: break
            continue
        empty = 0
        rows += [{k: x[k] for k in ('site', 'page', 'title', 'pdf')} for x in got]
        if p % 50 == 0: print(site, 'page', p, len(rows))
    return rows

docs = pd.DataFrame([r for s in SITES for r in all_pages(s)]).drop_duplicates(['title', 'pdf'])
docs.to_csv(f'{OUT}/document_titles.csv', index=False)

# title pattern seen on the Visakhapatnam site: "<place> -<n>, <part>-<area>, వార్డు నెం.<ward>"
PART = re.compile(r'^(?P<head>.*?)[\s,]+(?P<part>\d{1,4})\s*[-–]\s*(?P<area>.+)$')
WARD = re.compile(r'(?:వార్డు|వార్డ్|Ward)\s*(?:నెం|No)?\.?\s*(\d{1,3})', re.I)
def parse(t):
    m = PART.match(t or '')
    w = WARD.search(t or '')
    return pd.Series({'head': m['head'].strip(' -,') if m else '', 'part_no': int(m['part']) if m else None,
                      'area': m['area'].strip() if m else '', 'ward_no': int(w[1]) if w else None})
docs = pd.concat([docs, docs['title'].apply(parse)], axis=1)
docs.to_csv(f'{OUT}/document_titles_parsed.csv', index=False)
print(len(docs), 'documents;', docs['part_no'].notna().sum(), 'look like parts')
print(docs.groupby(['site', 'head']).size().sort_values(ascending=False).head(30))
''')

md("""Cell 2 prints the title groups (the text before the part number). Set `KEEP` below to the groups for **Kakinada City** and **Gajuwaka** (copy them from the printout), then run cell 3. It reads page 1 only of each part (the cover with area and section names), for a test of 5 parts first. Set `TEST = False` for all parts.""")

code(r'''# 3. Page 1 only of each part: area / section names. PDF is deleted right after.
import fitz, io
KEEP = {}            # e.g. {'kakinada': ['కాకినాడ నగరం'], 'visakhapatnam': ['గాజువాక']}  <- fill from cell 2 output
TEST = True
OCR = False          # True if page 1 has no text layer (scanned); installs Telugu OCR
if OCR:
    !apt-get -qq install -y tesseract-ocr tesseract-ocr-tel > /dev/null; pip -q install pytesseract
    import pytesseract
    from PIL import Image

sel = docs[docs.apply(lambda r: r['site'] in KEEP and any(k in r['head'] for k in KEEP[r['site']]), axis=1) & (docs['pdf'] != '')]
if TEST: sel = sel.head(5)
print(len(sel), 'parts to read')
done_f = f'{OUT}/part_page1.csv'
done = pd.read_csv(done_f) if os.path.exists(done_f) else pd.DataFrame(columns=['pdf'])
out = []
for _, r in sel.iterrows():
    if r['pdf'] in set(done['pdf']): continue
    try:
        b = requests.get(r['pdf'], headers=H, timeout=120).content
        d = fitz.open(stream=b, filetype='pdf')
        pg = d[0]
        txt = pg.get_text()
        how = 'text'
        if len(txt.strip()) < 50 and OCR:
            img = Image.open(io.BytesIO(pg.get_pixmap(dpi=200).tobytes('png')))
            txt, how = pytesseract.image_to_string(img, lang='tel+eng'), 'ocr'
        elif len(txt.strip()) < 50:
            how = 'no text (scanned): set OCR = True'
        d.close(); del b                      # nothing beyond page 1 is kept
        out.append({**r[['site', 'head', 'part_no', 'area', 'ward_no', 'title', 'pdf']].to_dict(), 'how': how, 'page1_text': txt})
        print(r['part_no'], how, len(txt), 'chars')
    except Exception as e:
        print('failed', r['title'][:60], e)
    time.sleep(1)
new = pd.DataFrame(out)
pd.concat([done, new]).to_csv(done_f, index=False)
if len(new): print(new.iloc[0]['page1_text'][:1500])
''')

md("""Cell 4 pulls the section (street / colony) names out of the page-1 text and builds the alias table. The first run is a test: check the printed sections look right.""")

code(r'''# 4. Section names -> alias table
pg = pd.read_csv(f'{OUT}/part_page1.csv')
SEC_LINE = re.compile(r'^\s*(\d{1,3})\s*[-.)]\s*(.{3,80})$')
STOP = ('సెంటర్', 'జంక్షన్', 'కూడలి', 'రోడ్డు', 'రోడ్', 'ఏరియా', 'సర్కిల్', 'దగ్గర', 'ఎదురుగా', 'వెనుక', 'ప్రక్కన')
def norm(s):
    s = re.sub(r'(వార్డు|వార్డ్)\s*నెం\.?\s*\d+', ' ', str(s))
    s = re.sub(r'[\d\.,()\-/:]+', ' ', s).replace('\u200c', '')
    for w in STOP: s = s.replace(w, ' ')
    return ' '.join(s.split())
rows = []
for _, r in pg.iterrows():
    secs = []
    for line in str(r['page1_text']).splitlines():
        m = SEC_LINE.match(line)
        if m: secs.append(m[2].strip())
    names = [('part_area', r['area'])] + [('section', s) for s in secs]
    for kind, n in names:
        k = norm(n)
        if len(k) >= 4:
            rows.append({'alias': n, 'alias_norm': k, 'kind': kind, 'site': r['site'], 'head': r['head'],
                         'part_no': r['part_no'], 'ward_no': r['ward_no'], 'source': r['pdf']})
alias = pd.DataFrame(rows).drop_duplicates(['alias_norm', 'head', 'part_no'])
alias.to_csv(f'{OUT}/alias_table.csv', index=False)
print(len(alias), 'aliases from', alias['part_no'].nunique(), 'parts')
print(alias.sample(min(20, len(alias)), random_state=1)[['alias', 'alias_norm', 'kind', 'part_no', 'ward_no']])
''')

md("""Cell 5 checks the Kakinada 2026 news (`political-intell/local_news_locations/kakinada_2026_full.csv`): how many items name one of these areas, and which ward or part they point to. Saves `kakinada_2026_area_matches.csv`.""")

code(r'''# 5. Match Kakinada 2026 news against the alias table
news = pd.read_csv('/content/drive/MyDrive/political-intell/local_news_locations/kakinada_2026_full.csv', dtype=str)
news['text'] = (news['POST_TITLE'].fillna('') + ' ' + news['LONG_DESCRIPTION'].fillna('')).str.replace('\u200c', '', regex=False)
kk = alias[alias['site'] == 'kakinada'].copy()
keys = sorted(set(kk['alias_norm']), key=len, reverse=True)
hits = []
for k in keys:
    m = news['text'].str.contains(re.escape(k), regex=True)
    for i in news.index[m]:
        hits.append({'row': i, 'alias_norm': k})
h = pd.DataFrame(hits)
if len(h):
    h = h.merge(kk[['alias_norm', 'part_no', 'ward_no', 'kind']].drop_duplicates('alias_norm'), on='alias_norm')
    h['RES2'] = news.loc[h['row'], 'RES2'].values
    h['POST_TITLE'] = news.loc[h['row'], 'POST_TITLE'].values
    h.to_csv(f'{OUT}/kakinada_2026_area_matches.csv', index=False)
    print(h['row'].nunique(), 'of', len(news), 'items name an area from the table')
    print(h['alias_norm'].value_counts().head(25))
    print(h.groupby('ward_no')['row'].nunique().sort_values(ascending=False).head(15))
else:
    print('no matches yet: check the alias table from cell 4')
''')

nb = {"cells": cells, "metadata": {"colab": {"provenance": []}, "kernelspec": {"display_name": "Python 3", "name": "python3"}, "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 0}
json.dump(nb, open('colab/city_areas/city_areas_test.ipynb', 'w'), ensure_ascii=False, indent=1)
print('ok')
