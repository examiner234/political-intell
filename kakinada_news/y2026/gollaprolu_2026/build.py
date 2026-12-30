"""Gollaprolu 2026 profile: every placed 2026 item read and given hand-set categories; misplaced ones skipped;
Gollaprolu items the automatic placing put elsewhere (mostly under a 'Kakinada:' title prefix) added back after reading.
Writes items.js and index.html."""
import sys, sqlite3, json, collections
sys.path.insert(0, '/mnt/project-files/kakinada_news/out/gollaprolu_2026')
from page import build, clean
T = {'pol': '''18794430 18817020 18817720 18993205 19006722 19337036 19450202 20392702 20593651 20597062 21063819 21098636 21109255
 21121686 21122512 21154890 21164519 21164545 21164612 21164719 21169122 21180844 21245985 21323171 21409287''',
 'crime': '19123120 19128623 19337036 19489441 19564903 19592987 19925314 20392702 20422570 20500833 20754506 20834066 20849373 21106695 21149851',
 'acc': '19072197 19238794 19494570 19545013 19814421 20062185 20068381 21095539 21354113',
 'health': '19326513 19932712 19955418 20400832 20409773',
 'infra': '18817020 18817720 19313243 19317240 19447204 20960742',
 'edu': '19656458 20054392 20312195 21295880',
 'land': '19447204',
 'agri': '19325433 19812911 20573515 20593651 20960742',
 'temple': '18882343 19486985 19505142 19530998 19545013 19814421 20819954 21245985 21263339 21323171 21491741 21497300 21525150 21531473',
 'other': '18956595 19450202 19694504 19842310 20099311 20123939 20456477 20646461'}
PLACEFIX = {'19564903': 'Tatiparthi', '18882343': 'Tatiparthi'}  # text names the village, title only the mandal
SKIP = {'19419422': 'Puducherry/Yanam election check posts, a district item; the Mallavaram there is not this mandal'}
# Read and judged to be Gollaprolu-mandal news though placed elsewhere: post_id -> (place, tags)
ADD = {'18898149': ('Chebrolu', 'acc'), '18912522': ('Chebrolu', 'acc'), '19081466': ('Chebrolu', 'pol health'),
 '19172027': ('Gollaprolu', 'agri'), '19250226': ('Gollaprolu', 'acc'), '19562944': ('Tatiparthi', 'crime'),
 '19600568': ('Gollaprolu', 'pol'), '19675018': ('Gollaprolu', 'edu'), '19785499': ('Chebrolu', 'edu'),
 '19786651': ('Chendurthi', 'land'), '19930611': ('Chendurthi', 'edu'), '20067978': ('Durgada', 'acc'),
 '20257366': ('Chebrolu', 'crime'), '20805779': ('Vannepudi', 'crime'), '21072745': ('Gollaprolu', 'pol'),
 '21177907': ('Gollaprolu', 'pol'), '21193311': ('Vannepudi', 'pol'), '21230013': ('Gollaprolu', 'pol'),
 '21241962': ('Durgada', 'pol temple'), '21362872': ('Durgada', 'pol'), '21434255': ('Gollaprolu', 'pol'),
 '21458335': ('K. Mallavaram', 'temple'), '21458651': ('Gollaprolu', 'pol infra'), '21504461': ('Gollaprolu', 'acc')}
tags = {}
for k, v in T.items():
    for p in v.split(): tags.setdefault(p, []).append(k)
c = sqlite3.connect('/mnt/project-files/kakinada_news/out/kakinada_2026.sqlite')
Q = 'select article_id,date,place,place_level,title,text,image_url,video_url,post_id from items '
rows = c.execute(Q + "where mandal='Gollaprolu' and place_level in ('mandal','panchayat','locality')").fetchall()
rows += c.execute(Q + 'where post_id in (%s)' % ','.join('?' * len(ADD)), list(ADD)).fetchall()
out, miss = [], []
for r in sorted(rows, key=lambda r: (r[1], r[8])):
    if r[8] in SKIP: continue
    if r[8] in ADD: p, t = ADD[r[8]][0], ADD[r[8]][1].split()
    else: p, t = PLACEFIX.get(r[8], r[2]), tags.get(r[8])
    miss += [r[8]] if not t else []
    out.append(dict(i=r[0], d=r[1], p=p, t=r[4].strip(), x=r[5].strip(), img=r[6], v=r[7], c=t or ['other']))
print(len(out), 'items (', len(out) - len(ADD), 'placed +', len(ADD), 'added ); untagged:', miss, 'tag ids not found:', set(tags) - {r[8] for r in rows})
open('/mnt/project-files/kakinada_news/out/gollaprolu_2026/items.js', 'w').write(clean('const ITEMS = ' + json.dumps(out, ensure_ascii=False, indent=0) + ';\n'))
print(collections.Counter(x for o in out for x in o['c']).most_common()); print(collections.Counter(o['p'] for o in out).most_common())
if len(sys.argv) > 1:
    D = '/mnt/project-files/kakinada_news/out/gollaprolu_2026/'
    head = open(D + 'head.html').read().replace('from 67 local news items', f'from {len(out)} local news items of 2026')
    build(out, head, open(D + 'body.html').read(), open(D + 'tail.js').read(), D + 'index.html')
