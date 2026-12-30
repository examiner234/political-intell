# Build items.json for Sana Satish Babu 2026, same fields as the 2025 page: i,d,t,x,m,p,cl,sl,cm,sh,ctx
import sys; sys.path.insert(0,'/mnt/project-files/kakinada_news/out'); from scrub import clean
import sqlite3,re,json,csv
c=sqlite3.connect('/mnt/project-files/kakinada_news/out/kakinada_2026.sqlite')
ZW=re.compile('[\u200b-\u200d\u2060\ufeff]')
strict=re.compile(r'(సానా|సాన|సనా|శానా)\s*సతీ|(ఎంపీ|MP|ఎం\.పీ)\s*సానా|(ఎంపీ|MP)\s*సతీ[శష]|సానా\s*(ప్రజా\s*)?దర్బార్|[\'‘]సానా|Sana\s*Satish',re.I)
# found by reading: name him only as "సతీశ్"/"సతీష్ బాబు" with his role
EXTRA={'LN-20260527-19978868','LN-20260530-19998127','LN-20260710-20343318'}
SKIP=set()  # namesakes found by reading
# context items that don't name him
CTX={'LN-20260331-19521372','LN-20261221-21500394','LN-20261003-20981678','LN-20260529-19988449'}
R={r['article_id']:r for r in csv.DictReader(open('/mnt/project-files/kakinada_news/out/kakinada_2026_reactions.csv',encoding='utf-8-sig'))}
O=[]
for a,d,t,x,m,p in c.execute('select article_id,date,title,text,mandal,place from items order by date,time'):
  s=ZW.sub('',t+' '+x)
  if a in SKIP: continue
  him=bool(strict.search(s)) or a in EXTRA
  if not him and a not in CTX: continue
  r=R[a]
  O.append(dict(i=a,d=d,t=t,x=x,m=m,p=p,cl=int(r['claps']),sl=int(r['slaps']),cm=int(r['comments']),sh=int(r['whatsapp_shares']),ctx=not him))
open('items.json','w').write(clean(json.dumps(O,ensure_ascii=False)))
print(len(O),sum(x['ctx'] for x in O))
