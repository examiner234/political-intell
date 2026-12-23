"""Rule-based church denomination guess from the church's name (AP churches, Google Places names).
Run: python3 classify.py <churches.csv> <out_dir>
Rules are tried top to bottom; first match wins. Each rule: (denomination, family, confidence, regex).
confidence: sure = the name states it; likely = a strong hint (an abbreviation, saint name, typical
Pentecostal-style word); unknown = nothing in the name tells us.
"""
import csv, re, sys, collections, random

def norm(s):
    s = s.lower()
    s = re.sub(r"[’'`]", '', s)
    s = re.sub(r'\.(?=[a-z]{2})', '. ', s)
    # join dotted / spaced abbreviations: C.S.I -> csi, R C M -> rcm, I.P.C -> ipc
    s = re.sub(r'\b((?:[a-z]\s*[.\s]\s*){1,4}[a-z])\b\.?',
               lambda m: re.sub(r'[.\s]', '', m.group(1)) if len(re.sub(r'[.\s]', '', m.group(1))) <= 5 else m.group(1), s)
    s = re.sub(r"[’'`]", '', s)
    s = re.sub(r'[^a-z0-9\u0C00-\u0C7F]+', ' ', s)
    return ' ' + s.strip() + ' '

W = lambda *ws: r'(?:' + '|'.join(ws) + r')'
# word-boundary helper for latin words (names are padded with spaces)
B = lambda *ws: r'(?<![a-z])' + W(*ws) + r's?(?![a-z])'

RULES = [
 # --- explicit denominations (sure) ---
 ('Jehovah\'s Witnesses','Other','sure', B('kingdom hall','jehovahs witness\\w*','jehovah witness\\w*')),
 ('Seventh-day Adventist','Other','sure', B('seventh day','7th day','adventist\\w*','sda')+'|అడ్వెంటిస్ట్'),
 ('Salvation Army','Other','sure', B('salvation army','salvationarmy')+'|సాల్వేషన్'),
 ('New Apostolic Church','Other','sure', B('new apostolic')),
 ('Mar Thoma','Other','sure', B('mar thoma','marthoma')),
 ('Believers Eastern Church','Other','sure', B('believers eastern','believers church','bec')),
 ('Catholic','Catholic','sure', B('r ?c ?m','rc','roman catholic','catholic\\w*','cathalic','cathlic','katholic','parish','diocese','velankanni','vailankanni','arogya matha','arokia matha','our lady','lourdu matha','lourdes','infant jesus','mary matha','mariamatha','marymatha','basilica','cathedral','convent','shrine','fathima','fatima','matha','maatha','mata','kanukamatha','kaanukamatha','arogyamatha')+'|క్యాథలిక్|కథోలిక్|కాథలిక్|ఆర్ ?సి ?ఎం|మరియ మాత|వేళాంగణ్ణి'),
 ('CSI (Church of South India)','Mainline Protestant','sure', B('csi','church of south india','c s i','spg')+'|సి ?ఎస్ ?ఐ'),
 ('CNI (Church of North India)','Mainline Protestant','sure', B('cni','church of north india')),
 ('Lutheran','Mainline Protestant','sure', B('luther\\w*','luthern','lutharan','luthran','luthren','ludharan','ludaran','lutharen','aelc','elc','andhra evangelical')+'|లూథరన్|లూథర్'),
 ('Methodist','Mainline Protestant','sure', B('methodist\\w*','mci','methodis')+'|మెథడిస్ట్'),
 ('Mennonite','Evangelical','sure', B('mennonite\\w*','menonite\\w*','m b church','mb church')),
 ('Baptist','Baptist','sure', B('bap\\w*tist\\w*','babtist\\w*','baptst','abm','cbm','cbcnc','stbc','sbc','tbc','american baptist','canadian baptist')+'|బాప్టిస్ట్|బాప్తిస్ట్'),
 ('Brethren / Godavari Delta Mission','Evangelical','sure', B('brethren','brothren','brothern','brethern','brotheren','bretheren','gdm','godavari delta')),
 ('Pentecostal (named)','Pentecostal','sure', B('pent\\w*cost\\w*','pent\\w*kost\\w*','ipc','tpm','assembl(?:y|ies) of god','ag','aog','full gospel','fgci','church of god','cog','apostolic','acf','aca')+'|పెంతెకొస్తు|పెంతుకొస్తు|పెంతెకోస్తు'),
 ('Bible Mission (Devadas)','Indigenous','sure', B('bible ?miss?i?on','devadas')+'|బైబిల్ మిషన్'),
 ('Laymen\'s Evangelical Fellowship','Indigenous','sure', B('lef','lefi','laymen\\w*','laymans')),
 ('Evangelical Church of India','Evangelical','sure', B('eci','evangelical church of india')),
 ('Church of Christ','Evangelical','sure', B('church of christ','churches of christ','coc')),
 ('Church of the Nazarene','Evangelical','sure', B('nazarene')),
 # --- strong hints (likely) ---
 ('Christian assemblies (Hebron / Bakht Singh or Brethren style)','Indigenous','likely', B('hebron','hebronu','jehovah ?shammah?','jehovashamma','christian assembl\\w*','christian assemby')+'|హెబ్రోను'),
 ('Catholic','Catholic','likely', B('st','saint','sts','sant')+r'\s+'+B('anthony\\w*','antony\\w*','mary\\w*','joseph\\w*','francis\\w*','xavier\\w*','theresa\\w*','teresa\\w*','ignatius','sebastian\\w*','jude\\w*','antonys','michael\\w*','dominic\\w*','alphonsa','don bosco','agnes','rita\\w*','ann\\w*','lucy','clare','patrick\\w*','vincent\\w*')
     +'|'+B('mother mary','mary statue','holy family','sacred heart','holy rosary','rosary','christ the king','holy cross','marian','mother of god','annai','matha statue','statue','grotto','holy redeemer','fatima')),
 ('CSI / Anglican-style (St. name)','Mainline Protestant','likely', B('st','saint')+r'\s+'+B('peter\\w*','paul\\w*','john\\w*','andrew\\w*','luke\\w*','mark\\w*','matthew\\w*','thomas\\w*','stephen\\w*','james\\w*','philip\\w*','george\\w*','barnabas','timothy\\w*','david\\w*','marks','johns','pauls','peters','thomas')
     +'|'+B('christ church','all saints','holy trinity','trinity church','epiphany','emmanuel memorial','centenary church')),
 ('Pentecostal / charismatic (independent, likely)','Pentecostal (likely)','likely',
     B('prayer','pray','prarthana','prardhana','prardana','pradhana','pradana','prarthanaa','prardhna','ministr\\w*','ministers','ministires','ministres','fellowship\\w*','revival\\w*','heaven\\w*','bethel\\w*','bethelu','zion','siyonu','seeyonu','sion','bethesda','bethestha','bethesta','hosanna\\w*','hosana','jehovah\\w*','yehova\\w*','jireh','nissi','shaddai','calvary','kalvari','calvari','manna','power\\w*','bless\\w*','praise','worship','aradhana','agni','fire','healing','deliverance','delivrence','miracle\\w*','prophet\\w*','sannidhi','sannidi','sahavasam','mahima','shalem','shalom','shekinah','shakina','elohim','glory','glorious','spirit\\w*','anoint\\w*','rhema','tower','maranatha','rehoboth','beracah','berachah','beraka','penuel','peniel','penuyelu','hermon','horeb\\w*','carmel','ebenezer','elim','sharon','canaan','gilgal','shiloh\\w*','moriah','gethsemane','jerusalem','bethany','bethaniya','bethlehem','philadelphia','dyvaswarupi','daivaswaroopi','daivaswarupi','dyvaswaroopi','divyaswarupi','swasthatha','abraham\\w*','revelation','harvest','rapture','kingdom','new life','living god','jeevamugala','sajivuni','krupa','kripa','dahinch\\w*','pastor','paster','bro','evangelist','gospel','suvartha','faith home','faith center','faith centre','prayer house','temple','tabernacle','sangam','sangham\\w*','sanghamu','samajam','vishwavani','viswavani','vishwa vani','rock','flock','kings','king of kings','living','house of god','gods house','home of')
     +'|ప్రార్థన|ప్రార్ధన|మినిస్ట్రీ|సీయోను|బేతేలు|హోసన్నా|కల్వరి|యెహోవా|మహిమ|సన్నిధి|కృప|ఆరాధన|సహవాసం|సువార్త|బెతెస్ద|ఎల్షద్దాయ్|షాలేము'),
 ('Protestant, type unknown','Protestant (likely)','likely',
     B('jesus','yesu','yesayya','yesuni','christ','kristu','kristhu','kreesthu','kreestu','christu','christhu','christian\\w*','saviour','saviors','christs','emmanuel','immanuel','grace','faith','hope','love','prema','bible','evangelical','holy','parishuddha\\w*','parisudda','good shepherd','shepherd','lord','prabhu','messiah','salvation','rakshana\\w*','redeem\\w*','cross','light','truth','satya','word','trinity','covenant','agape','peace','united','believers','new testament','alpha','omega','saviour','savior','victory','eternal','life','elshaddai','devuni','daiva','mission\\w*','chirst','cristian\\w*','bishop','rev','good news','good','memorial','devalayam','devalayamu','dhevalayam','mandir\\w*','mandhir\\w*')
     +'|క్రైస్ట్|యేసు|క్రీస్తు|దేవుని|దేవాలయం|మందిరం|మందిరము'),
]
COMPILED = [(d, f, c, re.compile(rx)) for d, f, c, rx in RULES]
CHURCHY = re.compile(B('church\\w*','chruch','charch\\w*','chuch','churh','chapel','cathedral','mandir\\w*','mandhir\\w*','prayer','ministr\\w*','fellowship','assembly','temple','devalayam','sangam\\w*','mission\\w*','parish','corps')+'|చర్చి|చర్చ్|మందిరం|మందిరము|దేవాలయం')
NOTCHURCH = re.compile(B('school','college','hospital','cemetery','graveyard','burial','hostel','colony','nagar','road','street','compound','office','youth','orphanage','home','statue','junction','centre','center'))

def classify(name):
    n = norm(name or '')
    if not n.strip():
        return ('No name', 'Unknown', 'unknown', 'blank name')
    for d, f, c, rx in COMPILED:
        m = rx.search(n)
        if m:
            return (d, f, c, m.group(0).strip())
    if not CHURCHY.search(n) and NOTCHURCH.search(n):
        return ('Maybe not a church (place name)', 'Unknown', 'unknown', NOTCHURCH.search(n).group(0).strip())
    return ('Unknown (no clue in name)', 'Unknown', 'unknown', '')

if __name__ == '__main__':
    src, out = sys.argv[1], sys.argv[2]
    rows = list(csv.DictReader(open(src, encoding='utf-8')))
    res = []
    for r in rows:
        d, f, c, rule = classify(r['name'])
        res.append(dict(place_id=r['id'], name=r['name'], district=r['district'], mandal=r['mandal'],
                        denomination=d, family=f, confidence=c, rule=rule))
    with open(f'{out}/church_denominations_ap.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=list(res[0])); w.writeheader(); w.writerows(res)
    tot = collections.Counter(x['denomination'] for x in res)
    fam = collections.Counter(x['family'] for x in res)
    conf = collections.Counter(x['confidence'] for x in res)
    with open(f'{out}/summary_statewide.csv', 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(['denomination', 'family', 'confidence', 'churches', 'pct'])
        famof = {}
        for x in res: famof[x['denomination']] = (x['family'], x['confidence'])
        for (d, c), k in collections.Counter((x['denomination'], x['confidence']) for x in res).most_common():
            w.writerow([d, famof[d][0], c, k, round(100*k/len(res), 1)])
    fams = [f for f, _ in fam.most_common()]
    by = collections.defaultdict(collections.Counter)
    for x in res: by[x['district']][x['family']] += 1
    with open(f'{out}/summary_by_district.csv', 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(['district', 'total'] + fams)
        for dist in sorted(by, key=lambda k: -sum(by[k].values())):
            w.writerow([dist, sum(by[dist].values())] + [by[dist][f] for f in fams])
    # top words among unknowns
    stop = set('church of the s a and in i c m st'.split())
    wc = collections.Counter()
    for x in res:
        if x['confidence'] == 'unknown':
            for t in set(norm(x['name']).split()):
                if t not in stop and len(t) > 2: wc[t] += 1
    with open(f'{out}/unknown_top_words.csv', 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(['word', 'unknown_names_with_it']); w.writerows(wc.most_common(300))
    print(len(res)); print(conf); print(fam.most_common()); print(tot.most_common())
    print(wc.most_common(80))
