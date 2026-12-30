import sys as _s; _s.path.insert(0,'/mnt/project-files/kakinada_news/out'); from scrub import clean  # drop data provider's name (harish, 2026-12-29)
# Builds leaders.json + index.html (four tabs) from leaders_raw.json (made by select.py) and the cropped photos in img/.
import json,os
D=os.path.dirname(os.path.abspath(__file__))
L=json.load(open(os.path.join(D,'leaders_raw.json')))
out=[]
for l in L:
    its=[]
    for i in l['items']:
        has=os.path.exists(os.path.join(D,'img',i['id']+'.webp'))
        its.append(dict(id=i['id'],d=i['d'],t=i['t'] or '',x=i['x'] or '',m=i['mandal'],main=i['main'],
                        pic=('img/'+i['id']+'.webp') if has else '',src=i['img'] if not has else ''))
    out.append(dict(key=l['key'],name=l['name'],party=l['party'],role=l['role'],place=l['place'],y25=l.get('y25'),items=its))
js=clean(json.dumps(out,ensure_ascii=False))
open(os.path.join(D,'leaders.json'),'w',encoding='utf-8').write(js)
tpl=open(os.path.join(D,'tpl.html'),encoding='utf-8').read()
open(os.path.join(D,'index.html'),'w',encoding='utf-8').write(clean(tpl))
for o in out: print(o['key'],len(o['items']),sum(1 for i in o['items'] if i['pic']))
