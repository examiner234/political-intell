"""Data for the Kakinada news map page: geo.json (SVG paths, already projected) and news.json (one item per line).
Run: python3 build_page_data.py <project-files dir> <sqlite> <out dir>"""
import json, sys, math, sqlite3
from shapely.geometry import shape, mapping
from shapely.ops import unary_union

base, db, out = sys.argv[1:4]
gp = [f for f in json.load(open(f'{base}/geo/gp/gp_real_lgd_ap.geojson'))['features'] if f['properties']['dtname'] == 'Kakinada']
md = [f for f in json.load(open(f'{base}/geo/clean/mandals_ap_tg.geojson'))['features'] if f['properties']['district'] == 'Kakinada']
mg = {f['properties']['mandal']: shape(f['geometry']) for f in md}
dist = unary_union(list(mg.values()))
ac = [f for f in json.load(open(f'{base}/geo/clean/assembly_ap_tg.geojson'))['features']
      if f['properties']['state'] == 'Andhra Pradesh' and shape(f['geometry']).intersects(dist)]
minx, miny, maxx, maxy = dist.bounds
c = math.cos(math.radians((miny + maxy) / 2)); W = 1000
k = W / ((maxx - minx) * c); H = round((maxy - miny) * k)
def P(x, y): return f"{(x - minx) * c * k:.1f},{(maxy - y) * k:.1f}"
def path(g, tol):
    g = g.simplify(tol, preserve_topology=True); s = []
    for poly in (g.geoms if hasattr(g, 'geoms') else [g]):
        if poly.geom_type != 'Polygon': continue
        for ring in [poly.exterior, *poly.interiors]:
            pts = [P(x, y) for x, y in ring.coords]
            s.append('M' + 'L'.join(pts) + 'Z')
    return ''.join(s)
def lab(g): p = g.representative_point(); return [round(float(v), 1) for v in P(p.x, p.y).split(',')]
pieces = {}
for f in gp:
    p = f['properties']; key = 'GP' + (p['gp_code'] or p['gpcode'])
    pieces.setdefault(key, [p['gp_name'] or p['gpname'], p['sdtname'], []])[2].append(shape(f['geometry']))
geo = dict(w=W, h=H,
    district=path(dist, 0.001),
    mandals=[dict(n=n, d=path(g, 0.0008), l=lab(g)) for n, g in mg.items()],
    gps=[dict(id=k2, n=v[0].title(), m=v[1], d=path(unary_union(v[2]), 0.0006), l=lab(unary_union(v[2]))) for k2, v in pieces.items()],
    acs=[dict(n=f['properties']['ac_name'], d=path(shape(f['geometry']), 0.001), l=lab(shape(f['geometry']).intersection(dist))) for f in ac])
json.dump(geo, open(f'{out}/geo.json', 'w'), ensure_ascii=False, separators=(',', ':'))
con = sqlite3.connect(db)
rows = con.execute("select article_id,date,title,text,image_url,video_url,place,place_level,place_id,mandal,ac,needs_review,other_fits,post_id from items order by time desc").fetchall()
with open(f'{out}/news.json', 'w') as fh:
    fh.write('[\n' + ',\n'.join(json.dumps(dict(i=r[0], d=r[1], t=r[2], x=r[3], img=r[4], v=r[5], p=r[6], lv=r[7], g=r[8], m=r[9], a=r[10], r=r[11], o=r[12]), ensure_ascii=False, separators=(',', ':')) for r in rows) + '\n]\n')
print(H, len(geo['gps']), len(geo['mandals']), [a['n'] for a in geo['acs']])
