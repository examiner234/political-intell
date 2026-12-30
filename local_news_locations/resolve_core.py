# Core of the Colab: settle place names left to review, using the full local news data file.
# Signals: (1) state-like columns (language, edition, etc.) learned from names already placed,
# (2) reporters: where else the same reporters post, (3) district names written in the items' text.
import re, collections, pandas as pd

NATIVE = {
 ('Andhra Pradesh','Alluri Sitharama Raju'):['అల్లూరి'],('Andhra Pradesh','Anakapalli'):['అనకాపల్లి'],
 ('Andhra Pradesh','Ananthapuramu'):['అనంతపురం','అనంతపురము'],('Andhra Pradesh','Annamayya'):['అన్నమయ్య జిల్లా'],
 ('Andhra Pradesh','Bapatla'):['బాపట్ల'],('Andhra Pradesh','Chittoor'):['చిత్తూరు'],
 ('Andhra Pradesh','Dr. B.R. Ambedkar Konaseema'):['కోనసీమ'],('Andhra Pradesh','East Godavari'):['తూర్పు గోదావరి','తూ.గో'],
 ('Andhra Pradesh','Eluru'):['ఏలూరు'],('Andhra Pradesh','Guntur'):['గుంటూరు'],('Andhra Pradesh','Kakinada'):['కాకినాడ'],
 ('Andhra Pradesh','Krishna'):['కృష్ణా జిల్లా','మచిలీపట్నం'],('Andhra Pradesh','Kurnool'):['కర్నూలు'],
 ('Andhra Pradesh','Markapuram'):['మార్కాపురం'],('Andhra Pradesh','Nandyal'):['నంద్యాల'],('Andhra Pradesh','NTR'):['ఎన్టీఆర్ జిల్లా','విజయవాడ'],
 ('Andhra Pradesh','Palnadu'):['పల్నాడు','నరసరావుపేట'],('Andhra Pradesh','Parvathipuram Manyam'):['పార్వతీపురం','మన్యం జిల్లా'],
 ('Andhra Pradesh','Polavaram'):['రంపచోడవరం','పోలవరం జిల్లా'],('Andhra Pradesh','Prakasam'):['ప్రకాశం జిల్లా','ఒంగోలు'],
 ('Andhra Pradesh','Sri Potti Sriramulu Nellore'):['నెల్లూరు'],('Andhra Pradesh','Sri Sathya Sai'):['సత్యసాయి','పుట్టపర్తి'],
 ('Andhra Pradesh','Srikakulam'):['శ్రీకాకుళం'],('Andhra Pradesh','Tirupati'):['తిరుపతి'],('Andhra Pradesh','Visakhapatnam'):['విశాఖ'],
 ('Andhra Pradesh','Vizianagaram'):['విజయనగరం'],('Andhra Pradesh','West Godavari'):['పశ్చిమ గోదావరి','భీమవరం','ప.గో'],
 ('Andhra Pradesh','Y.S.R. Kadapa'):['కడప'],
 ('Telangana','Adilabad'):['ఆదిలాబాద్'],('Telangana','Bhadradri Kothagudem'):['భద్రాద్రి','కొత్తగూడెం'],('Telangana','Hanumakonda'):['హనుమకొండ','హన్మకొండ'],
 ('Telangana','Hyderabad'):['హైదరాబాద్'],('Telangana','Jagitial'):['జగిత్యాల'],('Telangana','Jangoan'):['జనగామ'],
 ('Telangana','Jayashankar Bhupalapally'):['భూపాలపల్లి'],('Telangana','Jogulamba Gadwal'):['గద్వాల'],('Telangana','Kamareddy'):['కామారెడ్డి'],
 ('Telangana','Karimnagar'):['కరీంనగర్'],('Telangana','Khammam'):['ఖమ్మం'],('Telangana','Kumuram Bheem Asifabad'):['ఆసిఫాబాద్','కుమ్రంభీం','కుమురంభీం'],
 ('Telangana','Mahabubabad'):['మహబూబాబాద్'],('Telangana','Mahabubnagar'):['మహబూబ్‌నగర్','మహబూబ్ నగర్','పాలమూరు'],('Telangana','Mancherial'):['మంచిర్యాల'],
 ('Telangana','Medak'):['మెదక్'],('Telangana','Medchal Malkajgiri'):['మేడ్చల్','మల్కాజిగిరి'],('Telangana','Mulugu'):['ములుగు'],
 ('Telangana','Nagarkurnool'):['నాగర్‌కర్నూల్','నాగర్ కర్నూల్'],('Telangana','Nalgonda'):['నల్గొండ','నల్లగొండ'],('Telangana','Narayanpet'):['నారాయణపేట'],
 ('Telangana','Nirmal'):['నిర్మల్'],('Telangana','Nizamabad'):['నిజామాబాద్'],('Telangana','Peddapalli'):['పెద్దపల్లి'],('Telangana','Rajanna Sircilla'):['సిరిసిల్ల'],
 ('Telangana','Ranga Reddy'):['రంగారెడ్డి'],('Telangana','Sangareddy'):['సంగారెడ్డి'],('Telangana','Siddipet'):['సిద్దిపేట','సిద్ధిపేట'],
 ('Telangana','Suryapet'):['సూర్యాపేట'],('Telangana','Vikarabad'):['వికారాబాద్'],('Telangana','Wanaparthy'):['వనపర్తి'],('Telangana','Warangal'):['వరంగల్'],
 ('Telangana','Yadadri Bhuvanagiri'):['యాదాద్రి','భువనగిరి'],
 ('Tamil Nadu','Ariyalur'):['அரியலூர்'],('Tamil Nadu','Chengalpattu'):['செங்கல்பட்டு'],('Tamil Nadu','Chennai'):['சென்னை'],
 ('Tamil Nadu','Coimbatore'):['கோவை','கோயம்புத்தூர்'],('Tamil Nadu','Cuddalore'):['கடலூர்'],('Tamil Nadu','Dharmapuri'):['தர்மபுரி'],
 ('Tamil Nadu','Dindigul'):['திண்டுக்கல்'],('Tamil Nadu','Erode'):['ஈரோடு'],('Tamil Nadu','Kallakurichi'):['கள்ளக்குறிச்சி'],
 ('Tamil Nadu','Kancheepuram'):['காஞ்சிபுரம்'],('Tamil Nadu','Kanniyakumari'):['கன்னியாகுமரி','குமரி'],('Tamil Nadu','Karur'):['கரூர்'],
 ('Tamil Nadu','Krishnagiri'):['கிருஷ்ணகிரி'],('Tamil Nadu','Madurai'):['மதுரை'],('Tamil Nadu','Mayiladuthurai'):['மயிலாடுதுறை'],
 ('Tamil Nadu','Nagapattinam'):['நாகப்பட்டினம்','நாகை'],('Tamil Nadu','Namakkal'):['நாமக்கல்'],('Tamil Nadu','Perambalur'):['பெரம்பலூர்'],
 ('Tamil Nadu','Pudukkottai'):['புதுக்கோட்டை'],('Tamil Nadu','Ramanathapuram'):['ராமநாதபுரம்'],('Tamil Nadu','Ranipet'):['ராணிப்பேட்டை'],
 ('Tamil Nadu','Salem'):['சேலம்'],('Tamil Nadu','Sivaganga'):['சிவகங்கை'],('Tamil Nadu','Tenkasi'):['தென்காசி'],('Tamil Nadu','Thanjavur'):['தஞ்சாவூர்','தஞ்சை'],
 ('Tamil Nadu','The Nilgiris'):['நீலகிரி'],('Tamil Nadu','Theni'):['தேனி'],('Tamil Nadu','Thiruvallur'):['திருவள்ளூர்'],('Tamil Nadu','Thiruvarur'):['திருவாரூர்'],
 ('Tamil Nadu','Thoothukkudi'):['தூத்துக்குடி'],('Tamil Nadu','Tiruchirappalli'):['திருச்சி'],('Tamil Nadu','Tirunelveli'):['திருநெல்வேலி','நெல்லை'],
 ('Tamil Nadu','Tirupathur'):['திருப்பத்தூர்'],('Tamil Nadu','Tiruppur'):['திருப்பூர்'],('Tamil Nadu','Tiruvannamalai'):['திருவண்ணாமலை'],
 ('Tamil Nadu','Vellore'):['வேலூர்'],('Tamil Nadu','Viluppuram'):['விழுப்புரம்'],('Tamil Nadu','Virudhunagar'):['விருதுநகர்'],
 ('Puducherry','Puducherry'):['புதுச்சேரி','పుదుచ్చేరి'],('Puducherry','Karaikal'):['காரைக்கால்'],
}
ZW = dict.fromkeys(map(ord, '\u200c\u200d\u200b'), None)
PAT = {}
for k, names in NATIVE.items():
    for n in names: PAT[n.translate(ZW)] = k
RX = re.compile('|'.join(sorted(map(re.escape, PAT), key=len, reverse=True)))
SIGNAL_WORDS = ('STATE', 'EDITION', 'REGION', 'LANGUAGE', 'RES1', 'CITY')

class Counts:
    def __init__(self, review_names):
        self.review = set(review_names)
        self.sig = collections.Counter()     # (col, value, res2) -> posts
        self.wr = collections.Counter()      # (writer, res2) -> posts
        self.txt = collections.Counter()     # (res2, state, district) -> items naming that district
        self.n = collections.Counter()       # res2 -> posts
    def add(self, df, sig_cols):
        df = df.fillna('')
        self.n.update(df['RES2'])
        for c in sig_cols:
            self.sig.update(zip([c]*len(df), df[c].astype(str), df['RES2']))
        if 'WRITER_NAME' in df: self.wr.update(zip(df['WRITER_NAME'], df['RES2']))
        sub = df[df['RES2'].isin(self.review)]
        for r2, t, b in zip(sub['RES2'], sub.get('POST_TITLE', ''), sub.get('LONG_DESCRIPTION', '')):
            found = {PAT[m] for m in RX.findall((str(t) + ' ' + str(b)).translate(ZW))}
            for st, d in found: self.txt[(r2, st, d)] += 1

def resolve(C, loc, cand, sig_cols):
    loc = loc.copy()
    good = loc[loc['district'].notna() & loc['confidence'].isin(['high', 'medium'])]
    R = {r.name: (r.state, r.district) for r in good.itertuples()}
    # (1) learn state of each value of each signal column from names already placed
    vs = {c: collections.defaultdict(collections.Counter) for c in sig_cols}
    for (c, val, r2), k in C.sig.items():
        if r2 in R: vs[c][val][R[r2][0]] += k
    purity = {}
    for c in sig_cols:
        tot = sum(sum(x.values()) for x in vs[c].values()) or 1
        purity[c] = sum(max(x.values()) for x in vs[c].values() if x) / tot
    best = sorted(sig_cols, key=lambda c: -purity[c])
    sig_by = collections.defaultdict(list)
    for (c, val, r2), k in C.sig.items():
        if r2 in C.review: sig_by[(c, r2)].append((val, k))
    # (2) reporters: share of each writer's placed posts per district
    wd = collections.defaultdict(collections.Counter)
    for (w, r2), k in C.wr.items():
        if r2 in R and w: wd[w][R[r2]] += k
    wnames = collections.defaultdict(list)
    for (w, r2), k in C.wr.items():
        if r2 in C.review and w: wnames[r2].append((w, k))
    cands = collections.defaultdict(set)
    for r in cand.itertuples():
        if isinstance(r.district, str) and r.district: cands[r.name].add((r.state, r.district))
    dist_of_state = collections.defaultdict(set)
    for st, d in R.values(): dist_of_state[st].add(d)
    txt = collections.defaultdict(collections.Counter)
    for (r2, st, d), k in C.txt.items(): txt[r2][(st, d)] += k
    rows = []
    for r in loc[loc['district'].isna()].itertuples():
        n = r.name
        if C.n[n] == 0:
            rows.append((n, '', '', '', '', 'not in this file')); continue
        # state
        S = collections.Counter(); scol = ''
        for c in best[:2]:
            for val, k in sig_by[(c, n)]:
                tot = sum(vs[c][val].values())
                if not tot: continue
                for st, kk in vs[c][val].items(): S[st] += k * kk / tot
            if S: scol = c; break
        W = collections.Counter()
        for w, k in wnames.get(n, []):
            tot = sum(wd[w].values())
            for key, kk in wd[w].items(): W[key] += k * kk / tot
        state = r.state if isinstance(r.state, str) and r.state else ''
        if not state and S:
            st, v = S.most_common(1)[0]
            if v / sum(S.values()) >= 0.8: state = st
        if not state and W:
            ws = collections.Counter()
            for (st, d), k in W.items(): ws[st] += k
            st, v = ws.most_common(1)[0]
            if v / sum(ws.values()) >= 0.8: state = st
        allowed = {k for k in cands.get(n, set()) if not state or k[0] == state} or \
                  ({(state, d) for d in dist_of_state[state]} if state else set())
        Wf = collections.Counter({k: v for k, v in W.items() if k in allowed})
        Tf = collections.Counter({k: v for k, v in txt[n].items() if k in allowed})
        pick, conf, why = None, '', []
        if S: why.append(f"state col {scol}: " + ', '.join(f"{s} {v/sum(S.values()):.0%}" for s, v in S.most_common(2)))
        if Wf:
            (k1, v1), tot = Wf.most_common(1)[0], sum(Wf.values())
            why.append(f"reporters: {k1[1]} {v1/tot:.0%} of {tot:.0f}")
            if v1 / tot >= 0.6 and v1 >= 3: pick = k1; conf = 'medium'
        if Tf:
            (k2, v2), tot2 = Tf.most_common(1)[0], sum(Tf.values())
            why.append(f"text names {k2[1]} in {v2} of {C.n[n]} items")
            if pick and k2 != pick: conf = 'low'
            if not pick and v2 / tot2 >= 0.6 and v2 >= 3: pick = k2; conf = 'low'
        if not pick and len({k for k in allowed}) == 1 and state:
            pick = next(iter(allowed)); conf = 'medium'; why.append('only place of this name in that state')
        rows.append((n, state, pick[1] if pick else '', conf, 'full data' if pick else '', '; '.join(why)))
    res = pd.DataFrame(rows, columns=['name', 'state2', 'district2', 'confidence2', 'method2', 'evidence'])
    out = loc.merge(res, on='name', how='left')
    m = out['district2'].fillna('') != ''
    out.loc[m, 'state'] = out.loc[m, 'state2']; out.loc[m, 'district'] = out.loc[m, 'district2']
    out.loc[m, 'confidence'] = out.loc[m, 'confidence2']
    out.loc[m, 'match_method'] = out.loc[m, 'match_method'].fillna('') + ', settled with full data'
    s2 = out['state'].isna() & (out['state2'].fillna('') != '')
    out.loc[s2, 'state'] = out.loc[s2, 'state2']
    out = out.drop(columns=['state2', 'district2', 'confidence2', 'method2'])
    return out, purity
