# Picks the news items for four local (non-MLA, non-MP) leaders from the 2026 Kakinada local news data.
import sqlite3,re,json,csv,os
OUT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
c=sqlite3.connect(os.path.join(OUT,'kakinada_2026.sqlite'))
raw={r[0]:r for r in c.execute('select POST_ID,NORMAL_IMG_URL,FULL_IMG_URL,VIDEO_URL from items_raw')}
rows=list(c.execute('select article_id,post_id,date,title,text,mandal from items order by article_id'))
L=[
 dict(key='babi',name='కటకంశెట్టి బాబి',party='టీడీపీ',role='టీడీపీ రాష్ట్ర కార్యనిర్వాహక కార్యదర్శి (ఏప్రిల్ 2026 నుంచి); కాకినాడ రూరల్ టీడీపీ కో-ఆర్డినేటర్ (జూలైలో రూరల్ ఇన్‌ఛార్జ్‌గా పిల్లి అనంతలక్ష్మి నియామకం; నవంబర్ వార్తలో "రూరల్ మాజీ కో-ఆర్డినేటర్")',place='కాకినాడ రూరల్',
      pat=r'కటకం\s?శెట్టి\s?బాబ[ిీ]|కటకంశెట్టిబాబ[ిీ]|కటకం\s?శెట్టి\s?వెంకట\s?ప్రభాకర్',drop=[]),
 dict(key='tummala',name='తుమ్మల రామస్వామి (బాబు)',party='జనసేన',role='జనసేన కాకినాడ జిల్లా అధ్యక్షుడు; డీసీసీబీ ఛైర్మన్ (2026 అంతా ఈ రెండు పదవుల్లోనే)',place='కాకినాడ / పెద్దాపురం',
      pat=r'తుమ్మల\s?(?:రామస్వామి|బాబు)',drop=[]),
 dict(key='nagamani',name='జమ్మలమడక నాగమణి',party='వైసీపీ',role='వైసీపీ మహిళా విభాగం రాష్ట్ర ఉపాధ్యక్షురాలు (2026 అంతా ఇదే పదవి)',place='కాకినాడ రూరల్',
      pat=r'జమ్మల\s?మడక\s?నాగమణి|(?:వైసీపీ|మహిళా నేత)[^.]{0,60}నాగమణి|:\s?నాగమణి',drop=[]),
 dict(key='tokala',name='తోకల ప్రసాద్',party='సీపీఐ',role='ఏఐటీయూసీ కాకినాడ జిల్లా ప్రధాన కార్యదర్శి (ఏప్రిల్ 2026లో మళ్లీ ఎన్నిక); సీపీఐ జిల్లా సహాయ కార్యదర్శి',place='కాకినాడ నగరం',
      pat=r'తోకల\s?ప్రసాద్',drop=[]),
]
for l in L:
    items=[]
    for a,p,d,t,x,m in rows:
        s=(t or '')+' | '+(x or '')
        mm=re.search(l['pat'],s)
        if not mm or a in l['drop']: continue
        _,ni,fi,vi=raw[p]
        sc=2*bool(re.search(l['pat'],t or ''))+(mm.start()<len(t or '')+200)
        items.append(dict(id=a,d=d,t=t,x=x,mandal=m or '',img=ni or '',score=sc))
    l['items']=items
    print(l['key'],len(items),sum(1 for i in items if i['img']))
json.dump(L,open('leaders_raw.json','w'),ensure_ascii=False,indent=1)

# Drop namesakes (checked by hand): none among the 2026 matches (other Nagamanis/Tummalas/Tokalas don't match the patterns).
NAMESAKE=set()
# Obvious place misreads (read by hand): event was in Kakinada.
FIXM={'LN-20260322-19451711':'Kakinada (Rural)','LN-20260204-19046937':'Kakinada (Urban)'}
# Hand swaps of main (photo) items so the year's key turns show: (old -> new).
SWAP={'LN-20260708-20324292':'LN-20260708-20330437','LN-20260319-19424838':'LN-20260310-19348798','LN-20260204-19049426':'LN-20261123-21313165'}
Y25={'babi':34,'tummala':34,'nagamani':21,'tokala':35}
for l in L:
    l['items']=[i for i in l['items'] if i['id'] not in NAMESAKE]
    its=l['items']
    for i in its: i['mandal']=FIXM.get(i['id'],i['mandal'])
    l['y25']=Y25[l['key']]
    top=sorted([i for i in its if i['score']>=3],key=lambda i:i['id'])
    if len(top)>12: top=[top[int(k*len(top)/12)] for k in range(12)]
    rest=[i for i in its if 1<=i['score']<3 and i not in top] or []
    zero=[i for i in its if i['score']==0]
    pick=list(top)
    need=12-len(pick)
    pool=rest if len(rest)>=need else rest+zero
    pool=sorted(pool,key=lambda i:i['id'])
    if need>0 and pool:
        step=len(pool)/need
        pick+= [pool[int(k*step)] for k in range(min(need,len(pool)))]
    ids={i['id'] for i in pick}
    for a,b in SWAP.items():
        if a in ids: ids.discard(a); ids.add(b)
    for i in its: i['main']=i['id'] in ids
    print(l['key'],len(its),'main',len(ids))
json.dump(L,open('leaders_raw.json','w'),ensure_ascii=False,indent=1)
with open('photos_todo.txt','w') as f:
    for l in L:
        for i in l['items']:
            if i['main']: f.write(i['id']+' '+i['img']+'\n')
