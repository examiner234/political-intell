import sqlite3,json,csv
c=sqlite3.connect('/mnt/project-files/kakinada_news/out/kakinada_2026.sqlite')
dm={r[0] for r in csv.DictReader(open('/mnt/project-files/kakinada_news/out/places_kakinada.csv'))} if False else None
rows=c.execute("""select i.article_id,i.date,i.title,i.mandal,i.place,i.place_level,i.writer,r.OPTION_A_VOTES,r.WHATSAPP_SHARE_COUNT,r.POST_SHARE_FB_URL
from items i join items_raw r on r.POST_ID=i.post_id order by i.date,i.time""").fetchall()
w=csv.writer(open('/mnt/project-files/kakinada_news/out/kakinada_2026_reactions.csv','w',newline='',encoding='utf-8-sig'))
w.writerow(['article_id','date','title','mandal','place','place_level','writer','claps','slaps','comments','whatsapp_shares','link'])
for a,d,t,m,p,pl,wr,v,ws,u in rows:
    j=json.loads(v); link=('https://'+u.split('&desc=')[0]) if u else ''
    w.writerow([a,d,t.strip(),m,p,pl,(wr or '').replace('by ','',1).strip(),j['claps'],j['slaps'],j['comts'],int(ws or 0),link])
print(len(rows))
