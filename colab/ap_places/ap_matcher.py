"""AP place matcher for local news items. No LLM: looks up the place field (RES2), the title's dateline
("కాకినాడ: ...") and Telugu mandal/district names in the text against ap_places.csv (LGD codes).
    m = APMatcher('ap_places.csv', 'ap_mandal_periods.csv'); tag = m.match(item)   # item: one news record (dict)
tag: place, level, lgd_code, mandal, mandal_lgd, district_now, district_at_date, rule, confidence, review, candidates, mentions.
Same-name places that the text cannot settle get review=True and their candidates listed."""
import csv, re
from collections import defaultdict

def base(s):
    s = re.sub(r'([a-z])([A-Z])', r'\1 \2', str(s)).replace('_', ' ').replace('-', ' ').lower()
    s = re.sub(r'\((ct|cb|m|m corp\.?|og|census town|nm|np|tp|u|r)\)', ' ', s)
    s = re.sub(r'\b(urban|rural|town|city|nagaram|mandal|mandalam|district|dist)\b', ' ', s)
    s = re.sub(r'[^a-z ]', ' ', re.sub(r'\d+', ' ', s))
    return ' '.join(s.split())

def phon(s):
    s = base(s).replace(' ', '')
    for a, b in [('th', 't'), ('dh', 'd'), ('bh', 'b'), ('kh', 'k'), ('gh', 'g'), ('ph', 'p'), ('sh', 's'), ('zh', 'l'), ('ch', 'c'),
                 ('aa', 'a'), ('ee', 'i'), ('ii', 'i'), ('oo', 'u'), ('uu', 'u'), ('ou', 'u'), ('ai', 'ay'), ('w', 'v'), ('y', 'i'),
                 ('z', 'j'), ('q', 'k'), ('x', 'ks')]:
        s = s.replace(a, b)
    s = re.sub(r'(.)\1+', r'\1', s)
    s = re.sub(r'(pali|palli|pally|palle|pale|paly|pelli|pli)$', 'pali', s)
    s = re.sub(r'(peta|pet|pettah|petai)$', 'pet', s)
    s = re.sub(r'(puram|pur|pura|puri)$', 'pur', s)
    s = re.sub(r'(gudem|gudam)$', 'gudem', s)
    return re.sub(r'(a|u|e|i|am|um|an)$', '', s)

ZW = re.compile('[\u200b\u200c\u200d\ufeff]')
def te_norm(s):
    return ZW.sub('', str(s)).replace(' ', '').strip()

TE_WORD = re.compile('[\u0c00-\u0c7f\u200c\u200d]+')
SUFFIX = sorted(['లోని', 'లో', 'కు', 'కి', 'ను', 'నుంచి', 'నుండి', 'వద్ద', 'దగ్గర', 'పై', 'తో', 'లకు', 'ల్లో', 'వాసులు', 'వాసి',
                 'మండలం', 'మండల', 'జిల్లా', 'పట్టణం', 'పట్టణంలో', 'గ్రామం', 'గ్రామంలో', 'నగరం', 'రూరల్', 'అర్బన్'], key=len, reverse=True)
ALIAS = {'KKD': 'Kakinada', 'RJY': 'Rajahmundry', 'VZG': 'Visakhapatnam', 'VJA': 'Vijayawada', 'TPT': 'Tirupati'}
RANK = {'district': 0, 'mandal': 1, 'res2_name': 2, 'gp': 3, 'village': 4}

class APMatcher:
    def __init__(self, places_csv, periods_csv=None):
        self.en, self.te, self.dist = defaultdict(list), defaultdict(list), {}
        for r in csv.DictReader(open(places_csv, encoding='utf-8')):
            r['rank'] = RANK[r['level']]
            if r['level'] == 'district' and r['source'] == 'LGD': self.dist[r['district']] = r
            if r['name_en']: self.en[phon(r['name_en'])].append(r)
            if r['name_te']: self.te[te_norm(r['name_te'])].append(r)
        self.te_max = max(map(len, self.te)) if self.te else 0
        self.per, self.dper = defaultdict(list), defaultdict(list)
        if periods_csv:
            for r in csv.DictReader(open(periods_csv, encoding='utf-8')):
                p = (r['valid_from'], r['valid_to'] or '9999', r['district'])
                self.per[r['mandal_lgd']].append(p); self.dper[r['district_now']].append(p)

    def te_lookup(self, w):
        w = te_norm(w)
        if re.search('[a-zA-Z]', w):
            a = ALIAS.get(re.sub('[^A-Z]', '', w.upper()))
            return self.en.get(phon(a), []) if a else self.en.get(phon(w), []) if len(base(w)) > 3 else []
        if '.' in w: w = w.rsplit('.', 1)[-1]          # యూ.కొత్తపల్లి -> కొత్తపల్లి
        return self._te(w, '', 2)

    def _te(self, w, cut, depth):                     # strips case endings and words like జిల్లా / మండలం, up to two
        if w in self.te:
            c = self.te[w]
            if 'జిల్లా' in cut: c = [r for r in c if r['level'] == 'district']
            elif 'మండల' in cut: c = [r for r in c if r['level'] == 'mandal'] or c
            if c: return c
        if depth:
            for s in SUFFIX:
                if w.endswith(s) and len(w) - len(s) >= 2:
                    c = self._te(w[:-len(s)], cut + s, depth - 1)
                    if c: return c
        return []

    def mentions(self, text):                # Telugu district and mandal names in the text (one or two words)
        ws = TE_WORD.findall(text); found = {}
        for i in range(len(ws)):
            for w in (ws[i] + ws[i + 1] if i + 1 < len(ws) else None, ws[i]):
                if not w: continue
                for r in self.te_lookup(w):
                    if r['level'] in ('district', 'mandal'): found[(r['level'], r['lgd_code'])] = r
        return list(found.values())

    @staticmethod
    def top(cands):
        best = min(c['rank'] for c in cands)
        top = [c for c in cands if c['rank'] == best]
        key = (lambda c: c['district']) if best == 0 else (lambda c: c['mandal_lgd'] or c['district'] + '|' + c['mandal'])
        groups = {}
        for c in top: groups.setdefault(key(c), c)
        return list(groups.values())

    def at_date(self, mandal_lgd, date, now):
        if not date[:10]: return now
        if mandal_lgd:
            for f, t, d in self.per.get(str(mandal_lgd), []):
                if f <= date[:10] <= t: return d
            return now
        ds = sorted({d for f, t, d in self.dper.get(now, []) if f <= date[:10] <= t})   # a district: its mandals' district then
        return ' / '.join(ds) if ds else now

    def match(self, item):
        u = {k.upper(): v for k, v in item.items()}
        res2 = str(u.get('RES2') or '').strip()
        title = str(u.get('POST_TITLE') or ''); text = title + ' ' + str(u.get('LONG_DESCRIPTION') or '')
        date = str(u.get('PUBLISH_DATE') or u.get('POST_GMT') or '')
        men = self.mentions(text)
        m_mandals = {r['lgd_code'] for r in men if r['level'] == 'mandal'}
        m_dists = {r['district'] for r in men}
        sep = re.split(r'[:\-–]', title, maxsplit=1)[0].strip() if re.search(r'[:\-–]', title) else ''
        words = re.findall(r'[\u0c00-\u0c7f\u200c\u200d.]+|[A-Za-z.]+', title)
        heads = [h for h in [sep, ''.join(words[:2]), words[0] if words else ''] if h and len(h) <= 40]
        head = next((h for h in heads if self.te_lookup(h)), '')
        rule, conf, pick, cands = '', '', None, []
        if res2 and self.en.get(phon(res2)):
            cands = self.top(self.en[phon(res2)])
            if len(cands) == 1: pick, rule, conf = cands[0], 'place field', 'high'
            else:
                hit = [c for c in cands if c['mandal_lgd'] in m_mandals] or [c for c in cands if c['district'] in m_dists]
                if len(hit) == 1: pick, rule, conf = hit[0], 'place field, same name elsewhere, text names its mandal/district', 'medium'
                elif len({c['district'] for c in cands}) == 1: pick, rule, conf = self.dist[cands[0]['district']], 'place field, several mandals of one district', 'medium'
                else: rule = 'place field matches places in several mandals'
        if pick is not None and pick['level'] in ('district', 'mandal', 'res2_name') and head and len(head) <= 40:
            # the place field is often the reporter's desk area; the title's dateline can name a finer place inside it
            inside = [c for c in self.te_lookup(head) if c['district'] == pick['district'] and c['rank'] > pick['rank']
                      and (pick['level'] == 'district' or c['mandal_lgd'] == pick['mandal_lgd'])]
            inside = self.top(inside) if inside else []
            if len(inside) == 1: pick, rule = inside[0], 'place field, finer place from title dateline'
        if pick is None and head and len(head) <= 40:
            dc = self.te_lookup(head)
            sub = [c for c in dc if c['level'] == 'mandal' and any(d['level'] == 'district' and d['district'] == c['district'] for d in dc)]
            if sub: dc = sub
            if cands: dc = [c for c in dc if c['district'] in {x['district'] for x in cands}]   # must fit the place field
            if dc:
                c2 = self.top(dc)
                if len(c2) == 1: pick, rule, conf = c2[0], (rule + '; ' if rule else '') + 'title dateline', 'medium' if not res2 else 'low'
                else:
                    hit = [c for c in c2 if c['mandal_lgd'] in m_mandals] or [c for c in c2 if c['district'] in m_dists]
                    if len(hit) == 1: pick, rule, conf = hit[0], 'title dateline, settled by text', 'low'
                    elif len({c['district'] for c in c2}) == 1: pick, rule, conf = self.dist[c2[0]['district']], 'title dateline, several mandals of one district', 'low' if res2 else 'medium'
                    elif not cands: cands, rule = c2, 'title dateline matches places in several mandals'
        if pick is None and not cands and len(m_mandals) == 1 and len(m_dists) == 1:
            pick = next(r for r in men if r['level'] == 'mandal'); rule, conf = 'only mandal named in the text', 'low'
        out = dict(res2=res2, date=date[:10], place='', level='', lgd_code='', mandal='', mandal_lgd='', district_now='',
                   district_at_date='', rule=rule or ('no AP place found' if res2 or head else 'no place field or dateline'),
                   confidence=conf, review=False, candidates='', mentions='; '.join(sorted({r['name_te'] for r in men})))
        if pick is not None:
            out.update(place=pick['name_en'], level=pick['level'], lgd_code=pick['lgd_code'], mandal=pick['mandal'],
                       mandal_lgd=pick['mandal_lgd'], district_now=pick['district'],
                       district_at_date=self.at_date(pick['mandal_lgd'], date, pick['district']),
                       review=conf == 'low')
        elif cands:
            out['review'] = True
            out['candidates'] = ' | '.join(f"{c['name_en']} ({c['mandal']}, {c['district']})" for c in cands[:8])
        return out
