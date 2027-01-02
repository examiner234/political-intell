"""Builds the AP place lookup for ap_matcher.py from project files (LGD 8 Dec 2026 dump, mandal geo, district history,
the RES2 name list already placed, Telugu GP names). Run: python3 -I build_ap_lookup.py
Writes ap_places.csv and ap_mandal_periods.csv next to this file."""
import json, re, sys
from pathlib import Path
import pandas as pd
HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from ap_matcher import phon, te_norm
L = Path('/mnt/project-files/local_news_locations')
AP = 'Andhra Pradesh'

TE_DIST = {'Ananthapuramu': 'అనంతపురం', 'Chittoor': 'చిత్తూరు', 'Y.S.R. Kadapa': 'కడప', 'East Godavari': 'తూర్పు గోదావరి',
    'Guntur': 'గుంటూరు', 'Krishna': 'కృష్ణా', 'Kurnool': 'కర్నూలు', 'Sri Potti Sriramulu Nellore': 'నెల్లూరు', 'Prakasam': 'ప్రకాశం',
    'Srikakulam': 'శ్రీకాకుళం', 'Visakhapatnam': 'విశాఖపట్నం', 'Vizianagaram': 'విజయనగరం', 'West Godavari': 'పశ్చిమ గోదావరి',
    'Parvathipuram Manyam': 'పార్వతీపురం మన్యం', 'Anakapalli': 'అనకాపల్లి', 'Alluri Sitharama Raju': 'అల్లూరి సీతారామరాజు',
    'Kakinada': 'కాకినాడ', 'Dr. B.R. Ambedkar Konaseema': 'కోనసీమ', 'Eluru': 'ఏలూరు', 'Ntr': 'ఎన్టీఆర్', 'Bapatla': 'బాపట్ల',
    'Palnadu': 'పల్నాడు', 'Tirupati': 'తిరుపతి', 'Annamayya': 'అన్నమయ్య', 'Sri Sathya Sai': 'శ్రీ సత్యసాయి', 'Nandyal': 'నంద్యాల',
    'Markapuram': 'మార్కాపురం', 'Polavaram': 'పోలవరం'}
EN_DIST_ALIAS = {'Anantapur': 'Ananthapuramu', 'Nellore': 'Sri Potti Sriramulu Nellore', 'Kadapa': 'Y.S.R. Kadapa', 'Cuddapah': 'Y.S.R. Kadapa',
    'Konaseema': 'Dr. B.R. Ambedkar Konaseema', 'NTR': 'Ntr', 'Vizag': 'Visakhapatnam', 'ASR': 'Alluri Sitharama Raju',
    'Sathya Sai': 'Sri Sathya Sai', 'Manyam': 'Parvathipuram Manyam'}
TE_DIST_ALIAS = {'వైఎస్ఆర్ కడప': 'Y.S.R. Kadapa', 'విశాఖ': 'Visakhapatnam', 'అనంత': 'Ananthapuramu', 'ఉమ్మడి తూర్పు గోదావరి': 'East Godavari'}

v = pd.read_parquet(L / 'lgd/lgd_village_gp_crosswalk.parquet'); v = v[v.state_name.str.contains('Andhra')]
g = pd.read_parquet(L / 'lgd/lgd_gram_panchayats.parquet'); g = g[g.state_name.str.contains('Andhra')]
mand = pd.DataFrame([f['properties'] for f in json.load(open('/mnt/project-files/geo/clean/mandals_ap_tg.geojson'))['features']
                     if f['properties']['state'] == AP])
dcode = v.drop_duplicates('district_name').set_index('district_name')['district_code'].astype(int).to_dict()
# Telugu for mandals whose head town is not a GP (hand-made, Kakinada district first; check as we go)
TE_MANDAL_HAND = {'Gollaprolu': 'గొల్లప్రోలు', 'Samalkota': 'సామర్లకోట', 'Yeleswaram': 'ఏలేశ్వరం', 'Tuni': 'తుని',
    'Kakinada (Rural)': 'కాకినాడ రూరల్', 'Kakinada (Urban)': 'కాకినాడ', 'Kirlampudi': 'కిర్లంపూడి', 'Peddapuram': 'పెద్దాపురం',
    'Pithapuram': 'పిఠాపురం', 'Rowthulapudi': 'రౌతులపూడి', 'Jaggampeta': 'జగ్గంపేట', 'Gandepalle': 'గండేపల్లి', 'Kajuluru': 'కాజులూరు',
    'Karapa': 'కరప', 'Prathipadu': 'ప్రత్తిపాడు', 'Kothapalle': 'కొత్తపల్లి', 'Pedapudi': 'పెదపూడి', 'Sankhavaram': 'శంఖవరం',
    'Thondangi': 'తొండంగి', 'Kotananduru': 'కోటనందూరు', 'Thallarevu': 'తాళ్లరేవు'}
TELUGU = re.compile('[\u0c00-\u0c7f]')
rows = []
def add(level, lgd, en, te, mandal_lgd, mandal, district, source):
    te = te if isinstance(te, str) and TELUGU.search(te) else ''
    rows.append(dict(level=level, lgd_code=lgd, name_en=en, name_te=te, mandal_lgd=mandal_lgd, mandal=mandal,
                     district=district, district_lgd=dcode.get(district, ''), source=source))
for d, c in dcode.items(): add('district', c, d, TE_DIST.get(d, ''), '', '', d, 'LGD')
for a, d in EN_DIST_ALIAS.items(): add('district', dcode[d], a, '', '', '', d, 'alias')
for a, d in TE_DIST_ALIAS.items(): add('district', dcode[d], d, a, '', '', d, 'alias')

# mandals: geo list (LGD codes); Telugu name from the GP of the same name in that mandal
gp_m = v[v.lgd_gp_code.astype(str) != '0'].groupby('lgd_gp_code')['subdistrict_code'].agg(lambda s: s.mode().iat[0]).astype(int)
g['mandal_lgd'] = g.lgd_gp_code.astype(int).map(gp_m.to_dict() | {int(k): v_ for k, v_ in gp_m.items()})
m_by = mand.set_index('mandal_lgd')
te_m = {}
for r in g.dropna(subset=['mandal_lgd']).itertuples():
    ml = int(r.mandal_lgd)
    if ml in m_by.index and phon(r.gp_name) == phon(m_by.at[ml, 'mandal']) and isinstance(r.gp_name_local, str) and TELUGU.search(r.gp_name_local):
        te_m.setdefault(ml, r.gp_name_local)
for r in mand.itertuples():
    te = TE_MANDAL_HAND.get(r.mandal) if r.district == 'Kakinada' else None
    add('mandal', r.mandal_lgd, r.mandal, te or te_m.get(r.mandal_lgd, ''), r.mandal_lgd, r.mandal, r.district, 'LGD/geo')
mname = m_by['mandal'].to_dict(); mdist = m_by['district'].to_dict()
for r in g.itertuples():
    ml = int(r.mandal_lgd) if pd.notna(r.mandal_lgd) else ''
    add('gp', int(r.lgd_gp_code), r.gp_name, r.gp_name_local if r.gp_name_local != r.gp_name else '', ml,
        mname.get(ml, r.block_name), mdist.get(ml, r.district_name), 'LGD')
for r in v.drop_duplicates('village_code').itertuples():
    ml = int(r.subdistrict_code)
    add('village', int(r.village_code), r.village_name, '', ml, mname.get(ml, r.subdistrict_name), mdist.get(ml, r.district_name), 'LGD')
# RES2 names already placed in AP (30 Dec work): an alias with mandal where known
loc = pd.read_csv(L / 'out/location_state_district.csv'); loc = loc[loc.state == AP]
mk = {(phon(n), d): ml for ml, n, d in zip(mand.mandal_lgd, mand.mandal, mand.district)}
for r in loc.itertuples():
    mn = r.mandal_or_taluk if isinstance(r.mandal_or_taluk, str) else ''
    ml = mk.get((phon(mn), r.district), '') if mn else ''
    lvl = {'district': 'district', 'mandal/taluk': 'mandal', 'block': 'mandal'}.get(r.level, 'res2_name')
    add(lvl if lvl != 'mandal' or ml else 'res2_name', dcode.get(r.district, '') if lvl == 'district' else ml, r.name, '',
        ml, mname.get(ml, mn), r.district, f'RES2 list ({r.confidence})')
P = pd.DataFrame(rows)
P.to_csv(HERE / 'ap_places.csv', index=False)
per = pd.read_csv(L / 'district_history/mandal_district_periods.csv'); per = per[per.state == AP]
per[['mandal_lgd', 'mandal', 'district_now', 'district', 'valid_from', 'valid_to']].to_csv(HERE / 'ap_mandal_periods.csv', index=False)
print(P.level.value_counts().to_dict(), '| Telugu names:', int((P.name_te != '').sum()),
      '| mandals with Telugu:', len(te_m), 'of', len(mand))
