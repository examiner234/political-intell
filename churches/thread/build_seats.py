"""Build the small files the thread notebook needs (run once, offline):
  seats_ap_tg.geojson.gz  - assembly seats, clipped to each state, simplified for maps
  districts_ap_tg.geojson.gz - district outlines (2022+ districts), simplified
  seat_population.csv     - Census 2011 population per seat, area-weighted from mandals
  district_population.csv - Census 2011 population per current district
  mandal_main_seat.csv    - each mandal's main seat in its own state (fixes border tags)
Usage: python3 build_seats.py <geo_dir> <out_dir>
"""
import sys, pandas as pd, geopandas as gpd
G, O = sys.argv[1], sys.argv[2]
m = gpd.read_file(G + '/clean/mandals_ap_tg.geojson')[['state', 'district', 'mandal', 'mandal_lgd', 'geometry']]
a = gpd.read_file(G + '/clean/assembly_ap_tg.geojson')[['ac_no_2008', 'ac_name', 'geometry']]
pop = pd.read_csv(G + '/mandal_sc_st_census2011.csv')
U = 32644
m, a = m.to_crs(U), a.to_crs(U)
a['seat_state'] = a.ac_no_2008.map(lambda n: 'Telangana' if n <= 119 else 'Andhra Pradesh')

# 1. Mandal population. New mandals (no own 2011 figure) share their 2011 parent group's
#    population in proportion to area.
m['area'] = m.area
pop = pop.merge(m[['mandal_lgd', 'area']], on='mandal_lgd', how='left')
pop['pop'] = pop.total_pop_2011.astype(float)
for i in pop[pop['pop'].isna()].index:
    grp = [g.strip() for g in str(pop.at[i, 'group_members']).split(';')] if pd.notna(pop.at[i, 'group_members']) else []
    mem = pop[(pop.state == pop.at[i, 'state']) & pop.mandal.isin(grp)] if grp else pop.loc[[i]]
    pop.at[i, 'pop'] = pop.at[i, 'group_total_pop_2011'] * pop.at[i, 'area'] / (mem.area.sum() or pop.at[i, 'area'])
print('pop by state', pop.groupby('state')['pop'].sum().round().to_dict())
m = m.merge(pop[['mandal_lgd', 'pop']], on='mandal_lgd', how='left')

# 2. Cut mandals by seats. A piece whose seat belongs to the other state (Bhadrachalam seat
#    still covers the mandals moved to AP in 2014) goes to the mandal's main seat in its own state.
FIX = {'Kukunoor': 'Polavaram (ST)', 'Velairpadu': 'Polavaram (ST)', 'Chintur': 'Rampachodavaram(ST)',
       'Kunavaram': 'Rampachodavaram(ST)', 'Vararamachandrapuram': 'Rampachodavaram(ST)', 'Bhadrachalam': 'Rampachodavaram(ST)'}
pc = gpd.overlay(m, a, how='intersection', keep_geom_type=True)
pc['piece_area'] = pc.area
pc = pc[pc.piece_area > 1e4]   # drop slivers under 0.01 sq km
ok = pc.state == pc.seat_state
own = pc[ok].sort_values('piece_area', ascending=False).drop_duplicates('mandal_lgd').set_index('mandal_lgd').ac_no_2008
byname = a.set_index('ac_name').ac_no_2008
def main_seat(r):
    if r.state == 'Andhra Pradesh' and r.mandal in FIX: return byname[FIX[r.mandal]]
    if r.mandal_lgd in own: return own[r.mandal_lgd]
    near = gpd.sjoin_nearest(m[m.mandal_lgd == r.mandal_lgd][['geometry']], a[a.seat_state == r.state][['ac_no_2008', 'geometry']])
    return near.ac_no_2008.iloc[0]
ms = m.drop(columns='geometry').copy(); ms['main_ac_no_2008'] = ms.apply(main_seat, axis=1)
pc.loc[~ok, 'ac_no_2008'] = pc.loc[~ok, 'mandal_lgd'].map(ms.set_index('mandal_lgd').main_ac_no_2008)
print('pieces moved to own-state seat:', (~ok).sum(), pc.loc[~ok, ['state', 'mandal']].drop_duplicates().values.tolist())
pc['ac_name'] = pc.ac_no_2008.map(a.set_index('ac_no_2008').ac_name)
pc['w'] = pc.piece_area / pc.groupby('mandal_lgd').piece_area.transform('sum')
pc['pop_part'] = pc['pop'] * pc.w

seat = pc.groupby(['ac_no_2008', 'ac_name']).agg(state=('state', 'first'), pop_2011=('pop_part', 'sum'),
                                                   area_km2=('piece_area', lambda s: s.sum() / 1e6)).reset_index()
dist = pc.groupby(['ac_no_2008', 'district']).piece_area.sum().reset_index().sort_values('piece_area', ascending=False).drop_duplicates('ac_no_2008')
seat = seat.merge(dist[['ac_no_2008', 'district']], on='ac_no_2008')
seat['ac_no'] = seat.ac_no_2008.where(seat.ac_no_2008 <= 119, seat.ac_no_2008 - 119)
seat['pop_2011'] = seat.pop_2011.round().astype(int); seat['area_km2'] = seat.area_km2.round(1)
seat = seat[['state', 'ac_no', 'ac_no_2008', 'ac_name', 'district', 'pop_2011', 'area_km2']].sort_values(['state', 'ac_no'])
seat.to_csv(O + '/seat_population.csv', index=False)
print(seat.groupby('state').agg(n=('ac_no', 'size'), pop=('pop_2011', 'sum')))

d = m.groupby(['state', 'district']).agg(pop_2011=('pop', 'sum'), mandals=('mandal', 'size')).reset_index()
d['pop_2011'] = d.pop_2011.round().astype(int); d.to_csv(O + '/district_population.csv', index=False)
ms[['state', 'district', 'mandal', 'mandal_lgd', 'main_ac_no_2008']].to_csv(O + '/mandal_main_seat.csv', index=False)

# 3. Map shapes: seats rebuilt from the pieces (so each seat sits in one state), districts, simplified.
sg = pc.dissolve(by=['ac_no_2008'], as_index=False)[['ac_no_2008', 'geometry']]
sg = sg.merge(seat[['ac_no_2008', 'ac_no', 'ac_name', 'state', 'district']], on='ac_no_2008')
sg['geometry'] = sg.simplify(250).buffer(0)
sg.to_crs(4326).to_file('/tmp/seats.geojson', driver='GeoJSON', COORDINATE_PRECISION=4)
dg = m.dissolve(by=['state', 'district'], as_index=False)[['state', 'district', 'geometry']]
dg['geometry'] = dg.simplify(300).buffer(0)
dg.to_crs(4326).to_file('/tmp/districts.geojson', driver='GeoJSON', COORDINATE_PRECISION=4)
import gzip, shutil
for f in ['seats', 'districts']:
    with open(f'/tmp/{f}.geojson', 'rb') as s, gzip.open(f'{O}/{f}_ap_tg.geojson.gz', 'wb') as t: shutil.copyfileobj(s, t)
print('done')

# 4. Area-weighting badly undercounts city seats (a city mandal is shared by several seats by
#    area, not by people). So the main seat figure spreads each state's 2011 population over its
#    seats by each seat's share of registered voters (AP 2024, TG 2023 assembly elections, ECI).
if len(sys.argv) > 3:
    e = pd.read_csv(sys.argv[3])
    e = pd.concat([e[(e.year == 2024) & (e.state == 'Andhra Pradesh')], e[(e.year == 2023) & (e.state == 'Telangana')]])
    e = e[['state', 'ac_no', 'ac_name', 'electors', 'year']].rename(columns={'ac_name': 'eci_name', 'year': 'roll_year'})
    s = pd.read_csv(O + '/seat_population.csv').rename(columns={'pop_2011': 'pop_2011_area_weighted'})
    s = s.merge(e, on=['state', 'ac_no'], how='left')
    tot = s.groupby('state').pop_2011_area_weighted.transform('sum')
    s['pop_2011'] = (tot * s.electors / s.groupby('state').electors.transform('sum')).round().astype(int)
    s['electors'] = s.electors.astype(int)
    k = lambda x: ''.join(c for c in str(x).lower() if c.isalpha())
    bad = s[s.ac_name.map(k).str[:5] != s.eci_name.map(k).str[:5]]
    print('name checks to eyeball:', bad[['state', 'ac_no', 'ac_name', 'eci_name']].to_string())
    s[['state', 'ac_no', 'ac_no_2008', 'ac_name', 'district', 'pop_2011', 'electors', 'roll_year', 'pop_2011_area_weighted', 'area_km2']].to_csv(O + '/seat_population.csv', index=False)
