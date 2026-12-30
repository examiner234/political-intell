import sys as _s; _s.path.insert(0,'/mnt/project-files/kakinada_news/out'); from scrub import clean, left  # drop data provider's name (harish, 2026-12-29)
# 2026 copy of district_reactions/build_page.py (2025). Same layout; hand-written text rewritten from 2026 items; adds a 2025 vs 2026 block.
import csv,sqlite3,re,html,json,collections
B='/mnt/project-files/kakinada_news/out/'
OUT=B+'district_reactions_2026/'
def load(y):
  R=list(csv.DictReader(open(B+f'kakinada_{y}_reactions.csv',encoding='utf-8-sig')))
  for r in R:
    for k in ('claps','slaps','comments','whatsapp_shares'): r[k]=int(r[k])
    r.pop('link',None)  # never on a page
  return R
R=load('2026'); R25=load('2025')
c=sqlite3.connect(B+'kakinada_2026.sqlite')
X={a:(t,i,v,pf) for a,t,i,v,pf in c.execute('select article_id,text,image_url,video_url,place_found_in from items')}
X25={a:t for a,t in sqlite3.connect(B+'kakinada_2025.sqlite').execute('select article_id,text from items')}
TE={'Gandepalle':'గండేపల్లి','Gollaprolu':'గొల్లప్రోలు','Jaggampeta':'జగ్గంపేట','Kajuluru':'కాజులూరు','Kakinada (Rural)':'కాకినాడ రూరల్','Kakinada (Urban)':'కాకినాడ అర్బన్','Karapa':'కరప','Kirlampudi':'కిర్లంపూడి','Kotananduru':'కోటనందూరు','Kothapalle':'యు.కొత్తపల్లి','Pedapudi':'పెదపూడి','Peddapuram':'పెద్దాపురం','Pithapuram':'పిఠాపురం','Prathipadu':'ప్రత్తిపాడు','Rowthulapudi':'రౌతులపూడి','Samalkota':'సామర్లకోట','Sankhavaram':'శంఖవరం','Thallarevu':'తాళ్లరేవు','Thondangi':'తొండంగి','Tuni':'తుని','Yeleswaram':'ఏలేశ్వరం'}
# 2026 fix: many items start with just "కాకినాడ:" and were put in Kakinada (Urban), but the text names another mandal ("X(M)" / "X మండలం").
MT={k:('కొత్తపల్లి' if k=='Kothapalle' else v) for k,v in TE.items() if k!='Kakinada (Urban)'}
moved=0
FIX={'LN-20260303-19289944':'Kirlampudi'}  # text: కిర్లంపూడి(M) రమణయ్యపేట
for r in R:
  if r['article_id'] in FIX: r['mandal']=FIX[r['article_id']]
for r in R:
  if r['mandal']=='Kakinada (Urban)' and X[r['article_id']][3].startswith('title_prefix'):
    t=X[r['article_id']][0]
    hit={k for k,v in MT.items() if re.search(re.escape(v)+r'\s*(\(M\)|మండల|మం\.)',t)}
    if len(hit)==1: r['mandal']=hit.pop(); r['place']=''; moved+=1
MON=['జనవరి','ఫిబ్రవరి','మార్చి','ఏప్రిల్','మే','జూన్','జూలై','ఆగస్టు','సెప్టెంబర్','అక్టోబర్','నవంబర్','డిసెంబర్']
E_=html.escape
TAG=re.compile(r'<<\d*>>')
def tx(s): return TAG.sub('',s).strip()
def mname(m): return TE.get(m) or ('జిల్లా స్థాయి / ప్రాంతం తెలియదు' if not m else 'జిల్లా బయట')
def dte(d): y,m,dd=d.split('-'); return f'{int(dd)} {MON[int(m)-1]}'
def f(n): return f'{n:,}'
BY={r['article_id']:r for r in R}
order={}
def num(a):
  if a not in order: order[a]=len(order)+1
  return order[a]
def sup(*ids): return ''.join(f'<sup class="ref"><a href="#{a}" title="{E_(tx(BY[a]["title"]),quote=True)}">{num(a)}</a></sup>' for a in ids)
def lnk(r): num(r['article_id']); return f'<a class="tl" href="#{r["article_id"]}">{E_(tx(r["title"]))}</a>'
def top(key,n=10,pool=R): return sorted(pool,key=lambda r:(-r[key],r['date']))[:n]
# same political word list as the 2025 page
pol=re.compile(r'వైసీపీ|YCP|టీడీపీ|జనసేన|పవన్|చంద్రబాబు|జగన్|ఎమ్మెల్యే|ఎంపీ|మంత్రి|కూటమి|ఎమ్మెల్సీ|దాడిశెట్టి|కన్నబాబు|వర్మ|బొత్స|యనమల|కురసాల|ముద్రగడ|లోకేశ్|ప్రభుత్వ')
P=[r for r in R if pol.search(r['title']+' '+X[r['article_id']][0])]; NP=[r for r in R if not pol.search(r['title']+' '+X[r['article_id']][0])]
P25=[r for r in R25 if pol.search(r['title']+' '+X25[r['article_id']])]; NP25=[r for r in R25 if not pol.search(r['title']+' '+X25[r['article_id']])]
def share(G): s=sum(r['slaps'] for r in G); return round(100*s/max(1,s+sum(r['claps'] for r in G)))
K=('claps','slaps','comments','whatsapp_shares')
T={k:sum(r[k] for r in R) for k in K}; T25={k:sum(r[k] for r in R25) for k in K}
tc,ts,tm,tw=top('claps',1)[0],top('slaps',1)[0],top('comments',1)[0],top('whatsapp_shares',1)[0]
mg=collections.defaultdict(list)
for r in R: mg[r['mandal'] if r['mandal'] in TE else ''].append(r)
avg=lambda G,k: sum(r[k] for r in G)/len(G)
big=[m for m in TE if len(mg[m])>=25]
mlike=max(big,key=lambda m:avg(mg[m],'claps')); mdis=max(big,key=lambda m:avg(mg[m],'slaps'))
mo=collections.defaultdict(list)
for r in R: mo[int(r['date'][5:7])].append(r)
MXM=max(sum(r['claps'] for r in mo[k]) for k in mo)
pm=max(mo,key=lambda k:sum(r['claps'] for r in mo[k])); pd=max(mo,key=lambda k:sum(r['slaps'] for r in mo[k]))
assert (tc['article_id'],ts['article_id'],pm,pd)==('LN-20260310-19343959','LN-20260725-20472670',11,7)  # hand-written text below depends on these
jre=r'పవన్|జనసేన|జనసైనిక|డిప్యూటీ సీఎం'
j26=[r for r in top('claps',10) if re.search(jre,r['title'])]; j25=[r for r in top('claps',10,R25) if re.search(jre,r['title'])]
mud=[r for r in R if 'ముద్రగడ' in r['title']]
tig=[r for r in R if 'పులి' in r['title'] and r['date'][5:7]=='03']
nov=mo[11]; nov_el=sum(1 for r in nov if 'ఎన్నిక' in r['title']+X[r['article_id']][0])
sh_early=sum(r['whatsapp_shares'] for r in R if r['date'][5:7]<='04')
sh_mo={k:sum(r['whatsapp_shares'] for r in mo[k]) for k in mo}
# headline
h1='కాకినాడ జిల్లా 2026: లైక్స్ మంచి పనుల వార్తలకు, డిస్‌లైక్స్ మళ్లీ రాజకీయ మాటలకు'
lede=(f'2026లో (1 జనవరి నుంచి 29 డిసెంబర్ వరకు) కాకినాడ జిల్లా స్థానిక వార్తల డేటాలో వచ్చిన {f(len(R))} వార్తలకు పాఠకులు నొక్కిన చప్పట్లు (లైక్స్), చెంపదెబ్బలు (డిస్‌లైక్స్), కామెంట్లు, WhatsApp షేర్లు లెక్కపెట్టి అమర్చిన page. '
 f'ఎక్కువ లైక్స్ వచ్చింది వేట్లపాలెం బాణసంచా ప్రమాదంలో తండ్రిని కోల్పోయిన దివ్యాంగ బాలికకు నటుడు అల్లు అర్జున్ నెలకు రూ.7,500 సాయం ప్రకటించిన వార్తకు ({f(tc["claps"])}){sup(tc["article_id"])}; '
 f'ఎక్కువ డిస్‌లైక్స్ డీఎస్సీపై "లోకేశ్ ఎప్పుడు రాజీనామా చేస్తారు?" అన్న జక్కంపూడి రాజా వీడియోకు ({f(ts["slaps"])}){sup(ts["article_id"])}.')
figs=[(f(len(R)),'వార్తలు'),(f(T['claps']),'లైక్స్'),(f(T['slaps']),'డిస్‌లైక్స్'),(f(T['comments']),'కామెంట్లు'),(f(T['whatsapp_shares']),'WhatsApp షేర్లు')]
# findings (each read from the items cited)
s10=top('slaps',10)
F=[
 f'లైక్స్ టాప్ 10లో ఎక్కువగా మనసుకు హత్తుకునే, మంచి పని వార్తలు: అల్లు అర్జున్ సాయం, "పవన్ కళ్యాణ్ నా పాట వినాలి" అని పట్టుబట్టిన యు.కొత్తపల్లి అంధ చిన్నారి, బాదం ఆకుపై సైనికుల బొమ్మలు చెక్కిన చెందుర్తి విద్యార్థిని, రాత్రి అంబులెన్స్‌కు దారి చేసిన రంగంపేట మహిళా కానిస్టేబుల్, రోడ్డుపై పడిన ఇసుకను చీపురుతో ఊడ్చిన కాకినాడ ట్రాఫిక్ కానిస్టేబుల్, టైలర్ కొడుకు అఖిలేశ్‌కు రూ.కోటి ప్యాకేజీ.{sup("LN-20260310-19343959","LN-20260126-18961209","LN-20260522-19930611","LN-20260122-18924933","LN-20260513-19861965","LN-20260727-20487032")} '
 f'2025లో టాప్ 10లో {len(j25)} వార్తల పేర్లలో పవన్ / జనసేన ఉండగా, 2026లో {len(j26)} మాత్రమే (ఆ అంధ చిన్నారి కోరిక). దేశంలో ఇంకే ఆలయానికీ లేని ఎస్కలేటర్ తలుపులమ్మ లోవలో వస్తోందన్న వార్త లైక్స్‌లో 5వ స్థానంలో, WhatsApp షేర్లలో మొదటి స్థానంలో ఉంది.{sup("LN-20260330-19512791")}',
 f'డిస్‌లైక్స్ టాప్ 10 అన్నీ రాజకీయ మాటలే (2025లో 10లో 9), రెండు వైపులవీ: వైసీపీ వైపు జక్కంపూడి రాజా, కురసాల కన్నబాబు (మూడు వార్తలు), ముద్రగడ గిరిబాబు;{sup("LN-20260725-20472670","LN-20260119-18900451","LN-20261224-21520286","LN-20261014-21051242","LN-20260701-20270630")} '
 f'కూటమి వైపు జగ్గంపేట ఎమ్మెల్యే జ్యోతుల నెహ్రూ, ఎంపీ ఉదయ్ శ్రీనివాస్, రూరల్ ఎమ్మెల్యే పంతం నానాజీ, తుని చేమవరం సభలో సీఎం చంద్రబాబు;{sup("LN-20260530-19996548","LN-20261019-21084175","LN-20261203-21387319","LN-20260601-20013989")} '
 f'మిగిలినది "డిప్యూటీ సీఎంను ప్రశ్నిస్తే కేసులా?" అన్న బొజ్జా ఐశ్వర్య వీడియో.{sup("LN-20260705-20297643")}',
 f'రాజకీయ పదాలు ఉన్న వార్తల్లో ({f(len(P))} వార్తలు) లైక్స్ + డిస్‌లైక్స్‌లో {share(P)}% డిస్‌లైక్స్; మిగతా {f(len(NP))} వార్తల్లో {share(NP)}% మాత్రమే. 2025లో ఇవే {share(P25)}%, {share(NP25)}%; అంటే ఈ తేడా రెండేళ్లూ దాదాపు అలాగే ఉంది.',
 f'ఏడాదిలో పెద్ద కథ ముద్రగడ పద్మనాభం: వార్త పేరులో ఆయన పేరున్నవి {len(mud)}. జూన్‌లో ఆయన వెంటిలేటర్‌పై ఉండగా "రౌడీలకు ఇచ్చే విలువ మా నాన్నకు లేదా?" అని జగన్‌ను ప్రశ్నించిన కుమార్తె క్రాంతి పోస్ట్‌కు {f(BY["LN-20260623-20202186"]["claps"])} లైక్స్ (ఏడాదిలో 6వ స్థానం), "జగన్ మా కుటుంబానికి అండగా నిలిచారు" అన్న కుమారుడు గిరిబాబు మాటకు {f(BY["LN-20260701-20270630"]["slaps"])} డిస్‌లైక్స్.{sup("LN-20260623-20202186","LN-20260701-20270630")} '
 f'14 జూలై మరణం తర్వాత తండ్రి భౌతికకాయాన్ని క్రాంతి దూరం నుంచే చూడాల్సి వచ్చిన వార్తకు {BY["LN-20260715-20380482"]["comments"]} కామెంట్లు; "కాకినాడ జిల్లాకు ముద్రగడ జిల్లా పేరు పెట్టాలి" అన్న వార్తకు {BY["LN-20260801-20535962"]["claps"]} లైక్స్, {BY["LN-20260801-20535962"]["slaps"]} డిస్‌లైక్స్.{sup("LN-20260714-20378204","LN-20260715-20380482","LN-20260801-20535962")}',
 f'కామెంట్లు 2026లో ఎక్కువగా రాజకీయ వివాదాలకే: జక్కంపూడి ({f(tm["comments"])}), బొజ్జా ఐశ్వర్య, ముద్రగడ కుమార్తె.{sup("LN-20260725-20472670","LN-20260705-20297643","LN-20260623-20202186")} రాజకీయం కాని వాటిలో "జిల్లాలో ఇంధన కొరత లేదు" అన్న జేసీ ప్రకటనకు {BY["LN-20260427-19745506"]["comments"]} కామెంట్లు, లైక్స్ ({BY["LN-20260427-19745506"]["claps"]}) కంటే డిస్‌లైక్స్ ({BY["LN-20260427-19745506"]["slaps"]}) ఎక్కువ; గండేపల్లి దగ్గర NH-16 ప్రమాదం CCTV వీడియోకు {BY["LN-20261121-21298419"]["comments"]}.{sup("LN-20260427-19745506","LN-20261121-21298419")} 2025లో కామెంట్లు ఎక్కువగా గ్యాస్ డబ్బులు, కరెంట్ కోతలు లాంటి రోజువారీ సమస్యలకు వచ్చాయి.',
 f'WhatsApp షేర్లు ఎక్కువైనవి: లోవ ఎస్కలేటర్ ({f(tw["whatsapp_shares"])}), చంద్రగ్రహణం వేళ రమణయ్యపేటలో పళ్లెంలో నిలబెట్టిన రోకలి, ప్రత్తిపాడు ప్రాంతంలో పులి కారణంగా కత్తిపూడి–శంఖవరం రోడ్డు మూసివేత, విద్యార్థుల ఆటో ప్రమాదం, రష్యాలో ఐటీఐ ఉద్యోగాలు.{sup(*[r["article_id"] for r in top("whatsapp_shares",5)])} '
 f'మార్చిలో పులి సంచారంపై {len(tig)} వార్తలు వచ్చాయి, వాటికి కలిపి {f(sum(r["whatsapp_shares"] for r in tig))} షేర్లు.',
 f'నవంబర్‌లో లైక్స్ ఎక్కువ ({f(sum(r["claps"] for r in nov))}): స్థానిక సంస్థల ఎన్నికల నెల ({f(len(nov))} వార్తల్లో {nov_el}లో "ఎన్నిక" ఉంది). ఒకే ఇంట్లో గెలిచిన ఎంపీటీసీ దంపతులు, సామర్లకోటలో జనసేన తొలి ఫలితం, కాకినాడ మేయర్‌గా జనసేన బలపరిచిన ఆకుల భవాని గెలుపు ఆ నెల ఎక్కువ లైక్స్ పొందాయి.{sup("LN-20261107-21208030","LN-20261103-21176968","LN-20261130-21365177")} '
 f'డిస్‌లైక్స్ ఎక్కువ జూలైలో ({f(sum(r["slaps"] for r in mo[7]))}): ముద్రగడ మరణం, జక్కంపూడి, బొజ్జా ఐశ్వర్య వీడియోలు, యూట్యూబర్ ప్రశ్న రావణ్ అరెస్టులు ఆ నెలలోనే.{sup("LN-20260702-20280054")}',
 (f'ఒక్కో వార్తకు సగటు లైక్స్ ({round(avg(mg[mlike],"claps"))}), డిస్‌లైక్స్ ({round(avg(mg[mdis],"slaps"))}) రెండూ {TE[mlike]} మండలానికే ఎక్కువ (25+ వార్తలున్న మండలాల్లో);' if mlike==mdis else f'25+ వార్తలున్న మండలాల్లో ఒక్కో వార్తకు సగటున ఎక్కువ లైక్స్ {TE[mlike]} మండలానికి ({round(avg(mg[mlike],"claps"))}), ఎక్కువ డిస్‌లైక్స్ {TE[mdis]} మండలానికి ({round(avg(mg[mdis],"slaps"))});')+(f' ముద్రగడ నివాసం కిర్లంపూడిలోనే; అక్కడ ఎక్కువ లైక్స్ వచ్చిన వార్త ఆయన కుమార్తె కడసారి చూపు గురించే.{sup("LN-20260715-20380482")}' if mlike=='Kirlampudi' else '')+f' కాకినాడ అర్బన్‌కు వార్తలు ఎక్కువ ({f(len(mg["Kakinada (Urban)"]))}) కానీ ఒక్కో వార్తకు సగటు {round(avg(mg["Kakinada (Urban)"],"claps"))} లైక్స్.',
]
def rows(key,lab,n=10,pool=R,extra=None):
  out=[]
  for i,r in enumerate(top(key,n,pool),1):
    o=f'{f(r["claps"])} లైక్స్ · {f(r["slaps"])} డిస్‌లైక్స్ · {f(r["comments"])} కామెంట్లు · {f(r["whatsapp_shares"])} షేర్లు'
    out.append(f'<li><b class="big">{f(r[key]) if not extra else extra(r)}</b><div>{lnk(r)}<div class="m">{dte(r["date"])} · {E_(mname(r["mandal"]))} · {o}</div></div></li>')
  return f'<ol class="top">{"".join(out)}</ol>'
ratio_pool=[r for r in R if r['claps']+r['slaps']>=100]
for r in ratio_pool: r['_pct']=round(100*r['slaps']/(r['claps']+r['slaps']))
H=[]
H.append(f'''<header class="band"><div class="wrap top"><div><h1>{h1}</h1><p class="lede">{lede}</p>
<div class="figs">{"".join(f"<div><b>{a}</b>{b}</div>" for a,b in figs)}</div></div>
<div class="bars"><h3>నెలల వారీగా లైక్స్, డిస్‌లైక్స్</h3>{"".join(f'<div class="bar"><span>{MON[k-1]}</span><span class="two"><i style="width:{sum(r["claps"] for r in mo[k])/MXM*100:.1f}%"></i><i class="d" style="width:{sum(r["slaps"] for r in mo[k])/MXM*100:.1f}%"></i></span><b>{round(sum(r["claps"] for r in mo[k])/1000,1)}k</b></div>' for k in sorted(mo))}<p class="note">గులాబీ: లైక్స్, గోధుమ: డిస్‌లైక్స్. సంఖ్య = ఆ నెల లైక్స్ (వేలల్లో). డిసెంబర్ 29 వరకు డేటా.</p></div>
</div></header>''')
H.append(f'<section class="band"><div class="wrap"><h2>ముఖ్యాంశాలు</h2><ol class="find">{"".join(f"<li>{x}</li>" for x in F)}</ol></div></section>')
# 2025 vs 2026
TT=[('రాజకీయం',pol),('ప్రమాదం / నేరం',re.compile(r'ప్రమాద|మృతి|మృత|హత్య|అరెస్ట|దారుణ|ఆత్మహత్య|చోరీ|దొంగ|గాయ')),
 ('భక్తి / ఆలయాలు / పండుగలు',re.compile(r'ఆలయ|అమ్మవార|స్వామి|జాతర|ఉత్సవ|దేవాలయ|తీర్థం|శివరాత్రి|సంక్రాంతి|పండుగ|దేవస్థాన')),
 ('ఉద్యోగాలు / చదువు',re.compile(r'ఉద్యోగ|పోస్టుల|నోటిఫికేషన్|పరీక్ష|విద్యార్థ|పాఠశాల|స్కూల్|కాలేజ|అడ్మిషన్')),
 ('వాతావరణం / ప్రకృతి',re.compile(r'తుఫా|వర్ష|వాతావరణ|వరద|పులి|పాము|ఎండ'))]
def types(RR,XX):
  g=collections.defaultdict(list)
  for r in RR:
    s=r['title']+' '+XX(r['article_id']); g[next((n for n,p in TT if p.search(s)),'మిగతావి')].append(r)
  return g
g25=types(R25,lambda a:X25[a]); g26=types(R,lambda a:X[a][0])
def pc(a,b): d=round(100*(b-a)/a); return f'{"+" if d>0 else ""}{d}%'
cmp_rows=[('వార్తలు',len(R25),len(R)),('లైక్స్',T25['claps'],T['claps']),('డిస్‌లైక్స్',T25['slaps'],T['slaps']),('కామెంట్లు',T25['comments'],T['comments']),('WhatsApp షేర్లు',T25['whatsapp_shares'],T['whatsapp_shares'])]
ct=''.join(f'<tr><td>{a}</td><td>{f(b)}</td><td>{f(c_)}</td><td>{pc(b,c_)}</td></tr>' for a,b,c_ in cmp_rows)
ct+=f'<tr><td>ఒక్కో వార్తకు సగటు లైక్స్</td><td>{avg(R25,"claps"):.1f}</td><td>{avg(R,"claps"):.1f}</td><td>{pc(avg(R25,"claps"),avg(R,"claps"))}</td></tr>'
ct+=f'<tr><td>లైక్స్ + డిస్‌లైక్స్‌లో డిస్‌లైక్స్ శాతం</td><td>{share(R25)}%</td><td>{share(R)}%</td><td></td></tr>'
tn=[n for n,_ in TT]+['మిగతావి']
tt=''.join(f'<tr><td>{n}</td><td>{f(len(g25[n]))}</td><td>{avg(g25[n],"claps"):.0f}</td><td>{f(len(g26[n]))}</td><td>{avg(g26[n],"claps"):.0f}</td><td>{avg(g26[n],"slaps"):.0f}</td></tr>' for n in sorted(tn,key=lambda n:-avg(g26[n],'claps')))
b25=max(tn,key=lambda n:avg(g25[n],'claps')); b26=max(tn,key=lambda n:avg(g26[n],'claps'))
H.append(f'''<section class="band alt"><div class="wrap"><h2>2025తో పోలిక</h2><p class="sub">2025 సంఖ్యలు 2025 page లోనివే (6,041 వార్తలు, 8 జనవరి నుంచి). రెండు ఫైళ్లూ ఆయా రోజుల్లో తీసినవి కాబట్టి సంఖ్యలు ఆ రోజు నాటివి.</p><div class="grid2">
<div class="card"><h3>మొత్తాలు</h3><table class="cmp"><tr><th></th><th>2025</th><th>2026</th><th>మార్పు</th></tr>{ct}</table>
<p class="m">2026లో వార్తలు ఎక్కువైనా ఒక్కో వార్తకు లైక్స్ తగ్గాయి. WhatsApp షేర్లు జనవరి–ఏప్రిల్‌లోనే {f(sh_early)} (ఏడాది మొత్తంలో {round(100*sh_early/T["whatsapp_shares"])}%); మే నుంచి నెలకు {f(min(sh_mo[k] for k in range(5,13)))}–{f(max(sh_mo[k] for k in range(5,13)))} మాత్రమే. ఇది పాఠకుల మార్పా, షేర్ లెక్కింపులో మార్పా అన్నది ఈ డేటాలో తెలియదు; అందుకే షేర్ల పోలికను జాగ్రత్తగా చూడండి.</p></div>
<div class="card"><h3>ఏ రకం వార్తలకు ఎక్కువ లైక్స్</h3><table class="cmp"><tr><th>రకం</th><th>2025 వార్తలు</th><th>2025 సగటు లైక్</th><th>2026 వార్తలు</th><th>2026 సగటు లైక్</th><th>2026 సగటు డిస్‌లైక్</th></tr>{tt}</table>
<p class="m">ఒక్కో వార్తకు సగటు లైక్స్ 2025లో "{b25}" వార్తలకు ఎక్కువ, 2026లో "{b26}" వార్తలకు ({avg(g26[b26],"claps"):.1f}; రెండో స్థానంలో "{sorted(tn,key=lambda n:-avg(g26[n],"claps"))[1]}" {avg(g26[sorted(tn,key=lambda n:-avg(g26[n],"claps"))[1]],"claps"):.1f}, దాదాపు సమానం). రకం ప్రోగ్రామ్ పెట్టింది: వార్త పేరు + text లో మొదట దొరికిన పద గుంపు (రాజకీయం ముందు చూసింది, అదే 2025 రాజకీయ పదాల జాబితా). ప్రతి రకంలోనూ 2026 సగటు 2025 కంటే తక్కువ.</p></div>
</div></div></section>''')
H.append(f'''<section class="band"><div class="wrap"><h2>జిల్లా మొత్తం: టాప్ 10</h2><p class="sub">వార్త పేరు నొక్కితే కింద పూర్తి వార్త తెరుచుకుంటుంది.</p><div class="grid2">
<div class="card"><h3>ఎక్కువ లైక్స్ (చప్పట్లు)</h3>{rows("claps","")}</div>
<div class="card"><h3>ఎక్కువ డిస్‌లైక్స్ (చెంపదెబ్బలు)</h3>{rows("slaps","")}</div>
<div class="card"><h3>ఎక్కువ కామెంట్లు</h3>{rows("comments","")}</div>
<div class="card"><h3>ఎక్కువ WhatsApp షేర్లు</h3>{rows("whatsapp_shares","")}</div>
<div class="card"><h3>డిస్‌లైక్స్ శాతం ఎక్కువ (కనీసం 100 స్పందనలు)</h3><p class="m">ప్రమాదం, మరణం వార్తలకు చెంపదెబ్బ అంటే పాఠకుడి బాధ కూడా కావచ్చు.</p>{rows("_pct","",pool=ratio_pool,extra=lambda r:str(r["_pct"])+"%")}</div>
</div></div></section>''')
# mandals
ml=sorted([m for m in TE if mg[m]],key=lambda m:-sum(r['claps'] for r in mg[m]))
mx=max(avg(mg[m],'claps') for m in ml if len(mg[m])>=10)
cards=[]
for m in ml:
  G=mg[m]; a=top('claps',1,G)[0]; b=top('slaps',1,G)[0]
  bar='' if len(G)<10 else f'<div class="bar"><span>సగటు లైక్</span><i style="width:{avg(G,"claps")/mx*100:.0f}%"></i><b>{round(avg(G,"claps"))}</b></div><div class="bar q"><span>సగటు డిస్‌లైక్</span><i style="width:{avg(G,"slaps")/mx*100:.0f}%"></i><b>{round(avg(G,"slaps"))}</b></div>'
  cards.append(f'''<div class="card"><h3>{TE[m]}</h3><div class="role">{f(len(G))} వార్తలు · {f(sum(r["claps"] for r in G))} లైక్స్ · {f(sum(r["slaps"] for r in G))} డిస్‌లైక్స్ · {f(sum(r["comments"] for r in G))} కామెంట్లు</div>{bar}
<p><span class="tag">ఎక్కువ లైక్స్ ({f(a["claps"])})</span><br>{lnk(a)}</p>{'' if b is a else f'<p><span class="tag">ఎక్కువ డిస్‌లైక్స్ ({f(b["slaps"])})</span><br>{lnk(b)}</p>'}</div>''')
G=mg['']
H.append(f'''<section class="band alt"><div class="wrap"><h2>మండలాల వారీగా</h2><p class="sub">మొత్తం లైక్స్ ఎక్కువ ఉన్న మండలం ముందు. బార్లు = ఒక్కో వార్తకు సగటు (10 కంటే తక్కువ వార్తలున్న మండలాలకు చూపలేదు). "కాకినాడ:" అని మాత్రమే ఉన్న వార్తలు కాకినాడ అర్బన్‌లో పడ్డాయి; వాటిలో text లో వేరే మండలం పేరు "(M)" / "మండలం" తో స్పష్టంగా ఉన్న {moved} వార్తలను ఆ మండలానికి మార్చాం. {f(len(G))} వార్తలు జిల్లా స్థాయివి లేదా ప్రాంతం దొరకనివి, {f(sum(1 for r in R if r["mandal"] and r["mandal"] not in TE))} జిల్లా బయటివి; అవి మండలాల్లో లేవు కానీ పైన జిల్లా టాప్ లిస్టుల్లో ఉన్నాయి.</p><div class="mand">{"".join(cards)}</div></div></section>''')
# months
mr=[]
for k in sorted(mo):
  G=mo[k]; a=top('claps',1,G)[0]; b=top('slaps',1,G)[0]
  mr.append(f'<div class="card"><h3>{MON[k-1]}</h3><div class="role">{f(len(G))} వార్తలు · {f(sum(r["claps"] for r in G))} లైక్స్ · {f(sum(r["slaps"] for r in G))} డిస్‌లైక్స్</div><p><span class="tag">ఎక్కువ లైక్స్ ({f(a["claps"])}) · {E_(mname(a["mandal"]))}</span><br>{lnk(a)}</p>{"" if b is a else f"<p><span class=tag>ఎక్కువ డిస్‌లైక్స్ ({f(b['slaps'])}) · {E_(mname(b['mandal']))}</span><br>{lnk(b)}</p>"}</div>')
H.append(f'<section class="band"><div class="wrap"><h2>నెలల వారీగా</h2><p class="sub">ప్రతి నెల ఎక్కువ లైక్స్, ఎక్కువ డిస్‌లైక్స్ వచ్చిన వార్త.</p><div class="mand">{"".join(mr)}</div></div></section>')
# items
its=[]
for a,n in sorted(order.items(),key=lambda x:x[1]):
  r=BY[a]; t,img,v,_=X[a]
  med=(f'<a href="{E_(img)}" target="_blank" rel="noopener">ఫోటో</a> ' if img.startswith('https:') else '')+(f'<a href="{E_(v)}" target="_blank" rel="noopener">వీడియో</a> ' if v.startswith('https:') else '')
  its.append(f'<details class="it" id="{a}"><summary><div class="m">{n}. {dte(r["date"])} · {E_(mname(r["mandal"]))}{" · "+E_(r["place"]) if r["place"] and r["place"]!=r["mandal"] else ""} · {f(r["claps"])} లైక్స్ · {f(r["slaps"])} డిస్‌లైక్స్ · {f(r["comments"])} కామెంట్లు · {f(r["whatsapp_shares"])} షేర్లు</div><h3>{E_(tx(r["title"]))}</h3></summary><p>{E_(tx(t))}</p>{med}</details>')
H.append(f'''<section class="band alt" id="all"><div class="wrap"><h2>ఈ పేజీలోని {len(order)} వార్తలు</h2><p class="sub">పైన చిన్న అంకెలు ఈ జాబితాలోని నంబర్లు. వార్త మీద నొక్కితే పూర్తి text.</p>{"".join(its)}
<p class="note">ఆధారం: harish ఇచ్చిన స్థానిక వార్తల డేటా (2026, కాకినాడ జిల్లా, {f(len(R))} వార్తలు, 1 జనవరి – 29 డిసెంబర్). లైక్స్ = "చప్పట్లు", డిస్‌లైక్స్ = "చెంపదెబ్బలు"; ఇవి ఫైల్ తీసిన రోజు నాటి సంఖ్యలు, కాబట్టి డిసెంబర్ చివరి వార్తలకు స్పందనలు ఇంకా పెరగొచ్చు. మండలం ప్రోగ్రామ్ పెట్టింది (వార్త పేరు, text లోని ఊరి పేరుతో); 2026లో పేరు ముందు ఊరు లేని వార్తలు ఎక్కువ కాబట్టి కొన్ని తప్పుగా ఉండొచ్చు. "రాజకీయ వార్త" అంటే text లో పార్టీ, నాయకుడు, ఎమ్మెల్యే, మంత్రి, ప్రభుత్వం లాంటి పదం ఉన్నది (2025 page లోని అదే పదాల జాబితా). ఫోటో, వీడియో లింకులు బయటి సైట్లలో ఉన్నాయి; కొన్ని తెరుచుకోకపోవచ్చు. అన్ని వార్తల సంఖ్యలు kakinada_2026_reactions.csv లో ఉన్నాయి.</p></div></section>''')
head=open(B+'pithapuram_ac/head.html').read()
head=re.sub(r'<title>.*?</title>','<title>కాకినాడ జిల్లా 2026: లైక్స్, డిస్‌లైక్స్</title>',head)
head=re.sub(r'<meta name="claude:search"[^>]*>','<meta name="claude:search" content="Telugu page on how readers reacted to about 7,400 local news items from one district in 2026: the most liked, disliked, commented and shared items, by mandal and by month, a comparison with 2025, with each item openable.">',head)
css='''sup.ref{font-size:.68em;line-height:0;margin-left:1px}sup.ref a{color:var(--acc);text-decoration:none;padding:0 1px}sup.ref+sup.ref::before{content:",";color:#888}
.bar .two{display:flex;flex-direction:column;gap:2px}.bar .two i{height:9px}.bar .two i.d{background:var(--brown)}
.find{max-width:85ch;padding-left:1.2em}.find li{margin-bottom:10px}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:14px}
.top{list-style:none;margin:0;padding:0}.top li{display:grid;grid-template-columns:3.6em minmax(0,1fr);gap:10px;padding:7px 0;border-top:1px solid var(--line)}
.top .big{font:800 18px/1.4 Overpass,sans-serif;color:var(--acc);text-align:right}
a.tl{color:var(--ink);text-decoration:none;font-weight:600}a.tl:hover{color:var(--acc);text-decoration:underline}
.m{font-size:13px;color:var(--soft)}
.mand{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:14px}
.mand .bar{grid-template-columns:7.5em minmax(0,1fr) 2.4em}
table.cmp{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}table.cmp th,table.cmp td{padding:6px 6px;border-top:1px solid var(--line);text-align:right}table.cmp th:first-child,table.cmp td:first-child{text-align:left}table.cmp th{font-size:12px;color:var(--soft);font-weight:600}
'''
head=head.replace('</style>',css+'</style>')
js='''<script>{const go=()=>{const id=decodeURIComponent(location.hash.slice(1));if(!id.startsWith('LN-'))return;const el=document.getElementById(id);if(el){el.open=true;el.scrollIntoView?.({block:'start'});}};addEventListener('hashchange',go);go();}</script>'''
page=clean(head+'\n'+'\n'.join(H)+js+'\n</body>\n</html>\n')
open(OUT+'index.html','w').write(page)
print('j25',len(j25),'j26',len(j26),'mlike',mlike,mdis);print('items on page',len(order),'moved',moved,'left()',left(page) if callable(left) else '')
[print(x[:160]) for x in F]
