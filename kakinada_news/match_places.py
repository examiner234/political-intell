"""Find the place of each short news item.
Order: title prefix (text before ':'), then the title, then the body text.
Telugu words are spelled out in Latin letters and compared with the English place names.
A name that fits places in two different mandals goes to review."""
import re, csv, difflib, collections

V = dict(zip('అఆఇఈఉఊఋఎఏఐఒఓఔ', ['a','a','i','i','u','u','ru','e','e','ai','o','o','au']))
S = dict(zip('ాిీుూృెేైొోౌ', ['a','i','i','u','u','ru','e','e','ai','o','o','au']))
C = dict(zip('కఖగఘఙచఛజఝఞటఠడఢణతథదధనపఫబభమయరఱలళవశషసహ',
             'k k g g n c c j j n t t d d n t t d d n p p b b m y r r l l v s s s h'.split()))
VIRAMA, ANU = '\u0c4d', '\u0c02'

def translit(w):
    out, i = [], 0
    while i < len(w):
        ch = w[i]
        if ch in C:
            out.append(C[ch]); nxt = w[i+1] if i+1 < len(w) else ''
            if nxt in S: out.append(S[nxt]); i += 1
            elif nxt == VIRAMA: i += 1
            else: out.append('a')
        elif ch in V: out.append(V[ch])
        elif ch == ANU: out.append('m')
        elif ch.isascii() and ch.isalpha(): out.append(ch.lower())
        i += 1
    return ''.join(out)

def key(s):
    s = re.sub(r'\(.*?\)', '', s.lower())
    s = re.sub(r'\b[a-z]\.\s*', '', s)            # drop initials like "K."
    s = re.sub(r'[^a-z]', '', s)
    for a, b in [('th','t'),('dh','d'),('ph','p'),('bh','b'),('kh','k'),('gh','g'),('ch','c'),('sh','s'),
                 ('w','v'),('aa','a'),('ee','i'),('oo','u'),('ii','i'),('uu','u'),('m','n'),('z','j')]:
        s = s.replace(a, b)
    s = re.sub(r'(.)\1+', r'\1', s)
    s = re.sub(r'^ye', 'e', s)
    s = re.sub(r'e$', 'i', s)
    return s

ALIAS = {  # short forms seen in titles (Telugu or English) -> place name_en
    'kkd': 'Kakinada (Urban)', 'kakinad': 'Kakinada (Urban)', 'kakinada': 'Kakinada (Urban)',
    'kkdrural': 'Kakinada (Rural)', 'kakinadarural': 'Kakinada (Rural)',
    'rjy': 'Rajamahendravaram (Urban)', 'rajanandri': 'Rajamahendravaram (Urban)',
}
# Telugu spellings of Kakinada mandal towns that differ from the English LGD spelling
TE = {'సామర్లకోట': 'Samalkota', 'ప్రత్తిపాడు': 'Prathipadu', 'పత్తిపాడు': 'Prathipadu', 'రౌతులపూడి': 'Rowthulapudi',
      'కొత్తపల్లి': 'Kothapalle', 'శంఖవరం': 'Sankhavaram', 'ఏలేశ్వరం': 'Yeleswaram', 'కోటనందూరు': 'Kotananduru',
      'తాళ్లరేవు': 'Thallarevu', 'కాజులూరు': 'Kajuluru', 'గండేపల్లి': 'Gandepalle', 'కిర్లంపూడి': 'Kirlampudi',
      'పెదపూడి': 'Pedapudi', 'జగ్గంపేట': 'Jaggampeta', 'తొండంగి': 'Thondangi', 'గొల్లప్రోలు': 'Gollaprolu',
      'పెద్దాపురం': 'Peddapuram', 'పిఠాపురం': 'Pithapuram', 'తుని': 'Tuni', 'కరప': 'Karapa'}
ALIAS.update({translit(k): v for k, v in TE.items()})
ALIAS = {key(k): v for k, v in ALIAS.items()}
# Kakinada city areas and other well-known spots that are not LGD panchayats -> their mandal
LOCALITY = {'సర్పవరం': ('Sarpavaram', 'Kakinada (Rural)'), 'ఇంద్రపాలెం': ('Indrapalem', 'Kakinada (Rural)'),
            'వలసపాకల': ('Valasapakala', 'Kakinada (Rural)'), 'జగన్నాథపురం': ('Jagannadhapuram', 'Kakinada (Urban)'),
            'జగన్నాధపురం': ('Jagannadhapuram', 'Kakinada (Urban)'), 'సూర్యారావుపేట': ('Suryaraopeta', 'Kakinada (Urban)'),
            'జేఎన్టీయూకే': ('JNTU Kakinada', 'Kakinada (Urban)'), 'JNTUK': ('JNTU Kakinada', 'Kakinada (Urban)'),
            'ఏలేరు': ('Yeleru reservoir', 'Yeleswaram'), 'రూరల్': ('Kakinada Rural', 'Kakinada (Rural)')}
LOCALITY = {key(translit(k)): v for k, v in LOCALITY.items()}
OUTSIDE_WORDS = {'tugo': 'East Godavari', 'tugodavari': 'East Godavari'}
# place names that are also everyday Telugu words or leader names: skipped in running text
# (Monday, association, 'was', 'want', hall, fort, eyes, people's surnames, the temple city)
STOP_IN_TEXT = {'Somavaram', 'Sangam', 'Undi', 'Kavali', 'Mandapam', 'Kota', 'Kalla', 'Nadendla', 'Padmanabham', 'Tirupati', 'T.J.Nagaram'}
SUFFIXES = sorted(['లోని','లోనే','లో','ల్లో','కు','కి','కే','ను','ని','నుంచి','నుండి','తో','పై','లకు','లోకి','వాసి','వాసులు','ల'], key=len, reverse=True)

class Matcher:
    def __init__(self, places_csv):
        self.rows = list(csv.DictReader(open(places_csv, encoding='utf-8')))
        self.by_key = collections.defaultdict(list)
        self.by_name = {}
        for r in self.rows:
            if r['name_en'] not in self.by_name or r['level'] != 'outside_mandal':
                self.by_name[r['name_en']] = r  # a Kakinada place wins over a same-named place elsewhere
            k = key(r['name_en'])
            if len(k) >= 4: self.by_key[k].append(r)
        self.keys = list(self.by_key)
        # Kakinada mandal/town names: also matched by close spelling in running text (సామర్లకోట ~ Samalkota)
        self.mandal_keys = [key(r['name_en']) for r in self.rows if r['level'] == 'mandal']

    def lookup(self, word, fuzzy=False):
        if '.' in word and len(word.split('.')[-1]) > 2:
            word = word.split('.')[-1]  # drop initials like యూ. / U.
        k = key(translit(word))
        if k in LOCALITY:
            name, md = LOCALITY[k]; r = dict(self.by_name[md]); r.update(name_en=name, level='locality', place_id=''); return [r]
        if k in ALIAS: return [self.by_name[ALIAS[k]]] if ALIAS[k] in self.by_name else []
        if k in OUTSIDE_WORDS: return [{'name_en': OUTSIDE_WORDS[k], 'level': 'outside_district', 'mandal': '', 'district': OUTSIDE_WORDS[k], 'ac': '', 'pc': '', 'place_id': ''}]
        hit = self.by_key.get(k)
        if hit: return hit
        if fuzzy and len(k) >= 5:
            m = difflib.get_close_matches(k, self.keys, n=1, cutoff=0.85)
            if m: return self.by_key[m[0]]
        return []

    def words(self, text):
        """yield (word to look up, the word as written, the next word as written)"""
        toks = [w.replace('\u200c', '').strip('.') for w in re.findall(r'[\u0c00-\u0c7fA-Za-z.\u200c]+', text)]
        toks = [w for w in toks if w]
        for i, w in enumerate(toks):
            nxt = toks[i+1] if i+1 < len(toks) else ''
            yield w, w, nxt
            for s in SUFFIXES:
                if w.endswith(s) and len(w) > len(s) + 2:
                    yield w[:-len(s)], w, nxt; break

    def text_hits(self, text):
        out = []
        for form, orig, nxt in self.words(text):
            k = key(translit(form))
            if k == 'kakinada':
                if orig == 'కాకినాడ' and nxt.startswith('జిల్లా'):
                    continue  # "Kakinada district" says nothing about the place
                if nxt.startswith('రూరల్'):
                    out.append([self.by_name['Kakinada (Rural)']]); continue
            hits = [h for h in self.lookup(form) if h['name_en'] not in STOP_IN_TEXT]
            if hits: out.append(hits)
        return out

    def pick(self, hits):
        """prefer Kakinada places; a name that fits places in more than one mandal = review"""
        inside = [h for h in hits if h['level'] in ('panchayat', 'mandal')]
        use = inside or hits
        return use[0], len({h['mandal'] for h in use}) > 1

    def best(self, found):
        """first place named; but if a mandal is named and one of its panchayats too, take the panchayat"""
        p, amb = self.pick(found[0])
        if p['level'] == 'mandal':
            for hits in found[1:6]:
                sub = [h for h in hits if h['level'] == 'panchayat' and h['mandal'] == p['mandal']]
                if sub: return sub[0], False
        return p, amb

    def match(self, title, body):
        """returns (place row or None, where it was found, needs review, all hits of the chosen name)"""
        parts = title.split(':', 1)
        if len(parts) == 2 and len(parts[0].split()) <= 3:
            pre = parts[0].strip()
            k = key(translit(pre))
            if k in ALIAS and ALIAS[k] in self.by_name: hits = [self.by_name[ALIAS[k]]]
            else: hits = self.lookup(pre.split()[0], fuzzy=True) or self.lookup(pre.replace(' ', ''), fuzzy=True)
            if hits:
                p, amb = self.pick(hits)
                if p['level'] == 'mandal':  # refine with a panchayat of that mandal named in the text
                    p2, _ = self.best([[p]] + self.text_hits(parts[1] + ' ' + body[:300]))
                    if p2['level'] == 'panchayat': return p2, 'title_prefix+text', False, hits
                return p, 'title_prefix', amb, hits
        for src, text in (('title', title), ('text', body)):
            found = self.text_hits(text)
            if found:
                p, amb = self.best(found)
                return p, src, amb, found[0]
        if 'కాకినాడ' in title + body:  # only "Kakinada district" was said
            return {'name_en': 'Kakinada district', 'level': 'district', 'mandal': '', 'district': 'Kakinada',
                    'ac': '', 'pc': 'KAKINADA', 'place_id': ''}, 'text', False, []
        return None, 'none', False, []
