import sys as _s; _s.path.insert(0,'/mnt/project-files/kakinada_news/out'); from scrub import clean, left  # drop data provider's name (harish, 2026-12-29)
# Builds jatharas.json + index.html (2026) from the hand-grouped list in jatharas.py
import json,sqlite3,csv,os,collections
D=os.path.dirname(os.path.abspath(__file__)); OUT=os.path.dirname(D)
_s.path.insert(0,D); from jatharas import J
c=sqlite3.connect(os.path.join(OUT,'kakinada_2026.sqlite'))
raw={r[0]:r for r in c.execute('select POST_ID,NORMAL_IMG_URL,FULL_IMG_URL,VIDEO_URL from items_raw')}
it={r[1]:r for r in c.execute('select article_id,post_id,date,title,text from items')}
rx={r['article_id']:r for r in csv.DictReader(open(os.path.join(OUT,'kakinada_2026_reactions.csv'),encoding='utf-8-sig'))}
out=[]
for j in J:
  items=[]
  for p in j['ids']:
    a,_,d,t,x=it[p]; _,ni,fi,vi=raw[p]; r=rx.get(a,{})
    items.append(dict(id=a,d=d,t=t,x=x,img=ni or '',full=fi or ni or '',vid=(vi or '').split('?')[0] if vi and vi.startswith('https://') else '',
      cl=int(r.get('claps') or 0),cm=int(r.get('comments') or 0),sh=int(r.get('whatsapp_shares') or 0),link=''))
  items.sort(key=lambda i:i['id'])
  out.append(dict(j,ids=None,items=items,first=items[0]['d'],cl=sum(i['cl'] for i in items)))
for o in out: o.pop('ids')
js=clean(json.dumps(out,ensure_ascii=False,indent=1))
open(os.path.join(D,'jatharas.json'),'w',encoding='utf-8').write(js)
cnt=collections.Counter(o['k'] for o in out)
print(cnt, 'items', sum(len(o['items']) for o in out if o['k'] in 'vtd'))
tpl=open(os.path.join(D,'tpl.html'),encoding='utf-8').read()
h=clean(tpl.replace('/*DATA*/[]',json.dumps(out,ensure_ascii=False)))
open(os.path.join(D,'index.html'),'w',encoding='utf-8').write(h)
print('left:',left(js),left(h))
