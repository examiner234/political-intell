"""Each assembly seat's Lok Sabha seat (largest overlap). Usage: python3 build_pc_map.py <geo_dir>"""
import sys, pandas as pd, geopandas as gpd, thread_core as tc
s = tc.read_geo('seats_ap_tg.geojson.gz').to_crs(32644)
p = gpd.read_file(sys.argv[1] + '/clean/lok_sabha_ap_tg.geojson').to_crs(32644)
o = gpd.overlay(s[['ac_no_2008', 'state', 'geometry']], p.rename(columns={'state': 'pc_state'}), how='intersection', keep_geom_type=True)
o = o[o.state == o.pc_state]; o['a'] = o.area
m = o.sort_values('a', ascending=False).drop_duplicates('ac_no_2008')[['ac_no_2008', 'pc_no', 'pc_name']]
m['pc_name'] = m.pc_name.str.replace(r'\s*\(', ' (', regex=True).str.title().str.replace(r'\((Sc|St)\)', lambda x: '(' + x.group(1).upper() + ')', regex=True)
m.loc[m.ac_no_2008 > 119, 'pc_no'] -= 17   # AP Lok Sabha seats numbered 1-25
m.sort_values('ac_no_2008').to_csv('seat_pc.csv', index=False)
c = m.merge(s[['ac_no_2008', 'state']]).groupby(['state', 'pc_name']).size()
print(len(m), c.value_counts().to_dict()); print(c[c != 7])
