"""Builds section4_disclosures.ipynb. Reads departments.csv and section4_docs_found.csv
(next to this file) and embeds them, so the notebook needs nothing but Colab and Drive.
Run: python3 build_section4_nb.py"""
import json, pathlib, pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
depts = pd.read_csv(HERE / "departments.csv").fillna("")
docs = pd.read_csv(HERE / "section4_docs_found.csv").fillna("")

seed_sites = []
for r in depts.itertuples():
    for u in [r.website] + [x.strip() for x in r.other_sites.split(";")]:
        if u:
            seed_sites.append({"state": r.state, "department": r.department, "site": u})
seed_docs = docs.to_dict("records")
dept_list = depts[["state", "department"]].to_dict("records")

cells = []
def md(s): cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})
def code(s): cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})

md(r"""
# Section 4 (RTI) disclosures: every AP and Telangana department, 2021 to 2026

Finds and downloads each department's proactive disclosure under Section 4(1)(b) of the RTI Act, one copy per
year where one exists. Sites usually show only the latest copy, so older years come from the Internet Archive
(Wayback Machine). It only reads public pages.

**How to run**
1. Runtime > Run all. Allow Google Drive access when asked.
2. It is **resumable**: if Colab disconnects or the archive slows down, run all again. Finished work is skipped.

**What it does**
1. **Find:** for each department site (and its heads of department), it opens the home page and any page whose
   link mentions RTI, and keeps links to documents (PDF, Word, Excel) that look like RTI disclosures. It also asks
   the Wayback Machine for every RTI-looking document it ever saved on those sites, which finds copies that have
   since been taken down.
2. **Collect:** for each document, it takes the newest saved copy in each year from 2021 to 2026, skips copies
   that are identical to one already saved, and also tries the live site.

**Where results land** (in your Drive): `MyDrive/political-intell/section4/`
- `<state>/<department>/<year>__<source>__<file>`: the documents.
- `index.csv`: one row per saved file, with department, year, source (live or archive), snapshot date and original address.
- `summary.csv`: per department and year, how many documents were found. Departments with none are listed too.
- `found.jsonl`, `blocked.csv`: progress and sites that refused or failed, so you can look at them by hand.

A full run takes a while (roughly 1 to 3 hours) because of polite pauses for the archive.
""")

code(r"""
from google.colab import drive
drive.mount('/content/drive')
""")

code(r"""
# ---------- Settings ----------
OUT = '/content/drive/MyDrive/political-intell/section4'
YEARS = list(range(2021, 2027))          # one copy per year in this range
STATES = ['Andhra Pradesh', 'Telangana'] # drop one to run a single state
PAUSE_ARCHIVE = 1.5                      # seconds between archive requests
PAUSE_SITE = 0.5
MAX_PAGES_PER_SITE = 15                  # RTI pages to open per site
""")

code("SEED_SITES = " + json.dumps(seed_sites, ensure_ascii=False, indent=0) + "\n"
     "SEED_DOCS = " + json.dumps(seed_docs, ensure_ascii=False, indent=0) + "\n"
     "DEPARTMENTS = " + json.dumps(dept_list, ensure_ascii=False, indent=0) + "\n"
     "print(len(SEED_SITES), 'sites,', len(SEED_DOCS), 'known documents,', len(DEPARTMENTS), 'departments')")

code(r"""
import os, re, json, time, csv, hashlib, urllib.parse as up
import requests
from bs4 import BeautifulSoup
import pandas as pd

os.makedirs(OUT, exist_ok=True)
S = requests.Session()
S.headers['User-Agent'] = 'Mozilla/5.0 (research; RTI section 4 collector)'

DOC_EXT = ('.pdf', '.doc', '.docx', '.xls', '.xlsx', '.odt', '.rtf')
RTI_WORDS = re.compile(r'((?<![a-z])rti(?![a-z])|right[\s_-]*to[\s_-]*information|4\s*\(\s*1\s*\)|\b41\s*b\b|4[\s._-]*1[\s._-]*b|'
                       r'proactive|suo[\s-]*motu|సమాచార\s*హక్కు)', re.I)

def slug(s): return re.sub(r'[^A-Za-z0-9]+', '_', s).strip('_')[:80]

def get(url, timeout=40, tries=3, pause=0):
    for i in range(tries):
        try:
            r = S.get(url, timeout=timeout, allow_redirects=True)
            if r.status_code in (429, 503):
                time.sleep(10 * (i + 1)); continue
            return r
        except requests.RequestException as e:
            err = e; time.sleep(3 * (i + 1))
    return None

blocked = []
def note_block(state, dept, url, why):
    blocked.append({'state': state, 'department': dept, 'url': url, 'problem': why})
""")

code(r"""
# ---------- 1. Find disclosure documents ----------
FOUND = os.path.join(OUT, 'found.jsonl')
found = {}
if os.path.exists(FOUND):
    for line in open(FOUND):
        d = json.loads(line); found[(d['state'], d['department'], d['url'])] = d

def add(state, dept, url, how, label=''):
    key = (state, dept, url)
    if key in found: return
    d = {'state': state, 'department': dept, 'url': url, 'how': how, 'label': label[:200]}
    found[key] = d
    with open(FOUND, 'a') as f: f.write(json.dumps(d, ensure_ascii=False) + '\n')

for d in SEED_DOCS:
    if d['state'] in STATES: add(d['state'], d['department'], d['url'], 'seed', d.get('issued_by', ''))

def links(html, base):
    soup = BeautifulSoup(html, 'html.parser')
    for a in soup.find_all('a', href=True):
        yield up.urljoin(base, a['href'].strip()), ' '.join(a.get_text(' ').split())

def crawl_live(state, dept, site):
    r = get(site)
    if r is None or r.status_code >= 400:
        note_block(state, dept, site, 'live site: ' + ('no answer' if r is None else f'HTTP {r.status_code}')); return
    host = up.urlparse(r.url).netloc
    queue, seen = [r.url], set()
    while queue and len(seen) < MAX_PAGES_PER_SITE:
        page = queue.pop(0)
        if page in seen: continue
        seen.add(page)
        rr = r if page == r.url else get(page)
        time.sleep(PAUSE_SITE)
        if rr is None or rr.status_code >= 400 or 'html' not in rr.headers.get('content-type', ''): continue
        for u, text in links(rr.text, rr.url):
            low = u.lower().split('?')[0]
            hit = RTI_WORDS.search(u) or RTI_WORDS.search(text)
            if low.endswith(DOC_EXT) and hit:
                add(state, dept, u, 'live crawl', text)
            elif hit and up.urlparse(u).netloc == host and u not in seen:
                queue.append(u)

def crawl_archive(state, dept, site):
    host = up.urlparse(site if '://' in site else 'https://' + site).netloc
    host = host[4:] if host.startswith('www.') else host
    q = {'url': host, 'matchType': 'domain', 'output': 'json', 'fl': 'original,mimetype,timestamp',
         'filter': ['statuscode:200', r'urlkey:.*([^a-z]rti([^a-z]|$)|right.to.info|4(%28|[^a-z0-9]){0,2}1(%28|%29|[^a-z0-9]){0,4}b|41b|proactive|suo.mot).*'],
         'collapse': 'urlkey', 'limit': '5000'}
    r = get('https://web.archive.org/cdx/search/cdx?' + up.urlencode(q, doseq=True), timeout=90)
    time.sleep(PAUSE_ARCHIVE)
    if r is None or r.status_code != 200:
        note_block(state, dept, site, 'archive search: ' + ('no answer' if r is None else f'HTTP {r.status_code}')); return
    rows = r.json()[1:] if r.text.strip() else []
    for orig, mime, ts in rows:
        if orig.lower().split('?')[0].endswith(DOC_EXT) or 'pdf' in mime or 'word' in mime or 'excel' in mime or 'spreadsheet' in mime:
            add(state, dept, orig, 'archive search', '')

done_sites = set()
DONE_SITES = os.path.join(OUT, 'sites_done.txt')
if os.path.exists(DONE_SITES): done_sites = set(open(DONE_SITES).read().split('\n'))
for s in SEED_SITES:
    if s['state'] not in STATES or s['site'] in done_sites: continue
    print('find:', s['state'], '|', s['department'], '|', s['site'])
    crawl_live(s['state'], s['department'], s['site'])
    crawl_archive(s['state'], s['department'], s['site'])
    with open(DONE_SITES, 'a') as f: f.write(s['site'] + '\n')
print(len(found), 'documents found so far')
""")

code(r"""
# ---------- 2. Collect one copy per year ----------
INDEX = os.path.join(OUT, 'index.csv')
FIELDS = ['state', 'department', 'year', 'source', 'snapshot', 'url', 'saved_as', 'bytes', 'sha1', 'note']
have = pd.read_csv(INDEX) if os.path.exists(INDEX) else pd.DataFrame(columns=FIELDS)
done_keys = set(zip(have.url, have.year.astype(str), have.source))
seen_hash = {}
for r in have.itertuples(): seen_hash[(r.url, r.sha1)] = r.year

def save_row(row):
    new = not os.path.exists(INDEX)
    with open(INDEX, 'a', newline='') as f:
        w = csv.DictWriter(f, FIELDS)
        if new: w.writeheader()
        w.writerow(row)

def store(d, year, source, snapshot, content):
    sha = hashlib.sha1(content).hexdigest()
    if (d['url'], sha) in seen_hash:
        return {'note': f"same as {seen_hash[(d['url'], sha)]}", 'sha1': sha, 'bytes': len(content), 'saved_as': ''}
    name = os.path.basename(up.unquote(up.urlparse(d['url']).path)) or 'document'
    folder = os.path.join(OUT, slug(d['state']), slug(d['department']))
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{year}__{source}__{slug(os.path.splitext(name)[0])}{os.path.splitext(name)[1].lower()}")
    with open(path, 'wb') as f: f.write(content)
    seen_hash[(d['url'], sha)] = year
    return {'note': '', 'sha1': sha, 'bytes': len(content), 'saved_as': os.path.relpath(path, OUT)}

def looks_like_doc(r):
    ct = r.headers.get('content-type', '').lower()
    return r.status_code == 200 and len(r.content) > 500 and 'html' not in ct

for i, d in enumerate(sorted(found.values(), key=lambda x: (x['state'], x['department'], x['url']))):
    if d['state'] not in STATES: continue
    # live copy, filed under this year
    yr = time.strftime('%Y')
    if (d['url'], yr, 'live') not in done_keys:
        r = get(d['url'], timeout=60, tries=2)
        time.sleep(PAUSE_SITE)
        if r is not None and looks_like_doc(r):
            meta = store(d, yr, 'live', time.strftime('%Y%m%d'), r.content)
            save_row({**{k: d[k] for k in ('state', 'department', 'url')}, 'year': yr, 'source': 'live', 'snapshot': time.strftime('%Y%m%d'), **meta})
        else:
            save_row({**{k: d[k] for k in ('state', 'department', 'url')}, 'year': yr, 'source': 'live', 'snapshot': '', 'saved_as': '', 'bytes': 0, 'sha1': '',
                      'note': 'not on live site' if r is not None else 'live site did not answer'})
        done_keys.add((d['url'], yr, 'live'))
    # archive copies
    if all((d['url'], str(y), 'archive') in done_keys for y in YEARS): continue
    q = {'url': d['url'], 'output': 'json', 'fl': 'timestamp,digest', 'filter': 'statuscode:200',
         'from': str(YEARS[0]), 'to': str(YEARS[-1])}
    r = get('https://web.archive.org/cdx/search/cdx?' + up.urlencode(q), timeout=90)
    time.sleep(PAUSE_ARCHIVE)
    if r is None or r.status_code != 200:
        note_block(d['state'], d['department'], d['url'], 'archive list failed'); continue
    caps = r.json()[1:] if r.text.strip() else []
    by_year = {}
    for ts, dig in caps: by_year[int(ts[:4])] = ts   # keeps the newest capture of each year
    for y in YEARS:
        if (d['url'], str(y), 'archive') in done_keys: continue
        base = {k: d[k] for k in ('state', 'department', 'url')} | {'year': y, 'source': 'archive'}
        if y not in by_year:
            save_row(base | {'snapshot': '', 'saved_as': '', 'bytes': 0, 'sha1': '', 'note': 'no archive copy this year'})
        else:
            ts = by_year[y]
            rr = get(f'https://web.archive.org/web/{ts}id_/{d["url"]}', timeout=90)
            time.sleep(PAUSE_ARCHIVE)
            if rr is not None and looks_like_doc(rr):
                save_row(base | {'snapshot': ts} | store(d, y, 'archive', ts, rr.content))
            else:
                save_row(base | {'snapshot': ts, 'saved_as': '', 'bytes': 0, 'sha1': '', 'note': 'archive copy would not download'})
        done_keys.add((d['url'], str(y), 'archive'))
    if i % 20 == 0: print(i, 'documents done')
print('collect done')
""")

code(r"""
# ---------- 3. Summary ----------
idx = pd.read_csv(INDEX)
saved = idx[idx.saved_as.notna() & (idx.saved_as != '')]
summ = saved.pivot_table(index=['state', 'department'], columns='year', values='url', aggfunc='count', fill_value=0)
allrows = pd.DataFrame([d for d in DEPARTMENTS if d['state'] in STATES]).set_index(['state', 'department'])
summ = allrows.join(summ, how='left').fillna(0).astype(int)
summ['total'] = summ.sum(axis=1)
summ.to_csv(os.path.join(OUT, 'summary.csv'))
pd.DataFrame(blocked).to_csv(os.path.join(OUT, 'blocked.csv'), index=False)
print(len(saved), 'files saved')
print((summ.total == 0).groupby(level=0).sum().rename('departments with nothing'))
summ
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "name": "python3"},
      "language_info": {"name": "python"}, "colab": {"provenance": []}}, "nbformat": 4, "nbformat_minor": 0}
(HERE / "section4_disclosures.ipynb").write_text(json.dumps(nb, ensure_ascii=False, indent=1))
print("wrote section4_disclosures.ipynb with", len(cells), "cells")
