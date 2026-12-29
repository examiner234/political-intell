"""Build the Kakinada places list: panchayats + mandals of Kakinada district with AC and PC,
plus every other AP mandal (marked outside) so out-of-district places are recognised.
Inputs (project files): geo/gp/gp_real_lgd_ap.geojson, geo/clean/assembly_ap_tg.geojson, geo/clean/mandals_ap_tg.geojson
Run: python3 build_places.py <project-files dir> <out csv>"""
import json, sys, csv, collections
from shapely.geometry import shape, Point
from shapely.strtree import STRtree

base, out = sys.argv[1], sys.argv[2]
gp = json.load(open(f'{base}/geo/gp/gp_real_lgd_ap.geojson'))['features']
ac = [f for f in json.load(open(f'{base}/geo/clean/assembly_ap_tg.geojson'))['features'] if f['properties']['state'] == 'Andhra Pradesh']
mand = [f for f in json.load(open(f'{base}/geo/clean/mandals_ap_tg.geojson'))['features'] if f['properties']['state'] == 'Andhra Pradesh']
ac_geo = [shape(f['geometry']) for f in ac]
tree = STRtree(ac_geo)

def ac_of(pt):
    for i in tree.query(pt):
        if ac_geo[i].contains(pt):
            p = ac[i]['properties']; return p['ac_name'], p['pc_name']
    return '', ''

rows, by_mandal = [], collections.defaultdict(list)
# one row per panchayat (pieces merged), Kakinada only
pieces = collections.defaultdict(list)
for f in gp:
    p = f['properties']
    if p['dtname'] != 'Kakinada': continue
    pieces[(p['gp_code'] or p['gpcode'], p['gp_name'] or p['gpname'], p['sdtname'])].append(shape(f['geometry']))
for (code, name, md), geoms in pieces.items():
    g = geoms[0]
    for x in geoms[1:]: g = g.union(x)
    pt = g.representative_point()
    a, pc = ac_of(pt)
    by_mandal[md].append(a)
    rows.append(dict(place_id=f'GP{code}', name_en=name.title(), level='panchayat', mandal=md, district='Kakinada',
                     ac=a, pc=pc, lat=round(pt.y, 5), lon=round(pt.x, 5)))
for f in mand:
    p = f['properties']; g = shape(f['geometry']); pt = g.representative_point()
    inside = p['district'] == 'Kakinada'
    a, pc = ac_of(pt) if inside else ('', '')
    if inside and by_mandal.get(p['mandal']):  # mandal AC = most common AC of its panchayats
        a = collections.Counter(by_mandal[p['mandal']]).most_common(1)[0][0]
    rows.append(dict(place_id=f"MD{p['mandal_lgd']}", name_en=p['mandal'], level='mandal' if inside else 'outside_mandal',
                     mandal=p['mandal'], district=p['district'], ac=a, pc=pc, lat=round(pt.y, 5), lon=round(pt.x, 5)))
with open(out, 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
c = collections.Counter(r['level'] for r in rows); print(c)
