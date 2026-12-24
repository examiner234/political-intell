# Cell 3: search every leader, week by week, newest weeks first. Found videos go to found.csv and queue.txt for cell 4.
# Resumes after a restart. You can stop it any time and run cell 4 on what was found so far.
import csv, os, time, random, datetime as dt
from google.colab import drive
drive.mount("/content/drive")
OUT = "/content/drive/MyDrive/political-intell/youtube_transcripts"
os.makedirs(OUT, exist_ok=True)
WEEKS_BACK = 104            # about 2 years
SEARCH_PAUSE = (4, 8)       # random seconds between searches
BLOCK_WAIT = 15 * 60        # "not a bot": wait, try again; 3 in a row = stop
LEADERS, SEARCHED, FOUND, QUEUE = (f"{OUT}/{n}" for n in ["leaders.csv", "searched.csv", "found.csv", "queue.txt"])

# Starting list made by Claude; please correct it in Drive (leaders.csv). "search" = queries separated by |
STARTER = """name_te,name_en,party,role,search
చంద్రబాబు నాయుడు,N. Chandrababu Naidu,TDP,Chief Minister,చంద్రబాబు|Chandrababu Naidu
వైఎస్ జగన్ మోహన్ రెడ్డి,Y. S. Jagan Mohan Reddy,YSRCP,Party president,వైఎస్ జగన్|YS Jagan
పవన్ కళ్యాణ్,Pawan Kalyan,JSP,Deputy Chief Minister,పవన్ కళ్యాణ్|Pawan Kalyan
నారా లోకేష్,Nara Lokesh,TDP,Minister,నారా లోకేష్|Nara Lokesh
అచ్చెన్నాయుడు,K. Atchannaidu,TDP,Minister,అచ్చెన్నాయుడు|Atchannaidu
పల్లా శ్రీనివాసరావు,Palla Srinivasa Rao,TDP,,పల్లా శ్రీనివాసరావు|Palla Srinivasa Rao
పయ్యావుల కేశవ్,Payyavula Keshav,TDP,Minister,పయ్యావుల కేశవ్|Payyavula Keshav
వంగలపూడి అనిత,Vangalapudi Anitha,TDP,Minister,హోంమంత్రి అనిత|Vangalapudi Anitha
నిమ్మల రామానాయుడు,Nimmala Ramanaidu,TDP,Minister,నిమ్మల రామానాయుడు|Nimmala Ramanaidu
కొల్లు రవీంద్ర,Kollu Ravindra,TDP,Minister,కొల్లు రవీంద్ర|Kollu Ravindra
పొంగూరు నారాయణ,Ponguru Narayana,TDP,Minister,మంత్రి నారాయణ|Minister Narayana
అనగాని సత్యప్రసాద్,Anagani Satya Prasad,TDP,Minister,అనగాని సత్యప్రసాద్|Anagani Satya Prasad
కింజరాపు రామ్మోహన్ నాయుడు,Ram Mohan Naidu Kinjarapu,TDP,Union Minister,రామ్మోహన్ నాయుడు|Ram Mohan Naidu
కొమ్మారెడ్డి పట్టాభి రామ్,Kommareddy Pattabhi Ram,TDP,Spokesperson,పట్టాభి|Pattabhi
బుద్దా వెంకన్న,Buddha Venkanna,TDP,,బుద్దా వెంకన్న|Buddha Venkanna
బొండా ఉమా,Bonda Umamaheswara Rao,TDP,,బొండా ఉమా|Bonda Uma
దేవినేని ఉమా,Devineni Umamaheswara Rao,TDP,,దేవినేని ఉమా|Devineni Uma
సోమిరెడ్డి చంద్రమోహన్ రెడ్డి,Somireddy Chandramohan Reddy,TDP,,సోమిరెడ్డి|Somireddy
వర్ల రామయ్య,Varla Ramaiah,TDP,,వర్ల రామయ్య|Varla Ramaiah
నాదెండ్ల మనోహర్,Nadendla Manohar,JSP,Minister,నాదెండ్ల మనోహర్|Nadendla Manohar
కందుల దుర్గేష్,Kandula Durgesh,JSP,Minister,కందుల దుర్గేష్|Kandula Durgesh
నాగబాబు,Konidela Nagababu,JSP,,నాగబాబు|Nagababu
దగ్గుబాటి పురందేశ్వరి,Daggubati Purandeswari,BJP,MP,పురందేశ్వరి|Purandeswari
సత్యకుమార్ యాదవ్,Satya Kumar Yadav,BJP,Minister,సత్యకుమార్ యాదవ్|Satya Kumar Yadav
పీవీఎన్ మాధవ్,PVN Madhav,BJP,,పీవీఎన్ మాధవ్|PVN Madhav
సుజనా చౌదరి,Sujana Chowdary,BJP,,సుజనా చౌదరి|Sujana Chowdary
సీఎం రమేష్,C. M. Ramesh,BJP,MP,సీఎం రమేష్|CM Ramesh
సజ్జల రామకృష్ణారెడ్డి,Sajjala Ramakrishna Reddy,YSRCP,,సజ్జల|Sajjala Ramakrishna Reddy
బొత్స సత్యనారాయణ,Botcha Satyanarayana,YSRCP,,బొత్స సత్యనారాయణ|Botcha Satyanarayana
పేర్ని నాని,Perni Nani,YSRCP,,పేర్ని నాని|Perni Nani
కొడాలి నాని,Kodali Nani,YSRCP,,కొడాలి నాని|Kodali Nani
అంబటి రాంబాబు,Ambati Rambabu,YSRCP,,అంబటి రాంబాబు|Ambati Rambabu
ఆర్కే రోజా,R. K. Roja,YSRCP,,ఆర్కే రోజా|RK Roja
గుడివాడ అమర్నాథ్,Gudivada Amarnath,YSRCP,,గుడివాడ అమర్నాథ్|Gudivada Amarnath
విడదల రజిని,Vidadala Rajini,YSRCP,,విడదల రజిని|Vidadala Rajini
పెద్దిరెడ్డి రామచంద్రారెడ్డి,Peddireddy Ramachandra Reddy,YSRCP,,పెద్దిరెడ్డి|Peddireddy Ramachandra Reddy
ధర్మాన ప్రసాదరావు,Dharmana Prasada Rao,YSRCP,,ధర్మాన ప్రసాదరావు|Dharmana Prasada Rao
అనిల్ కుమార్ యాదవ్,Anil Kumar Yadav,YSRCP,,అనిల్ కుమార్ యాదవ్|Anil Kumar Yadav
జోగి రమేష్,Jogi Ramesh,YSRCP,,జోగి రమేష్|Jogi Ramesh
కాకాణి గోవర్ధన్ రెడ్డి,Kakani Govardhan Reddy,YSRCP,,కాకాణి గోవర్ధన్ రెడ్డి|Kakani Govardhan Reddy
వైవీ సుబ్బారెడ్డి,Y. V. Subba Reddy,YSRCP,,వైవీ సుబ్బారెడ్డి|YV Subba Reddy
వైఎస్ అవినాష్ రెడ్డి,Y. S. Avinash Reddy,YSRCP,MP,అవినాష్ రెడ్డి|Avinash Reddy
మిథున్ రెడ్డి,P. V. Midhun Reddy,YSRCP,MP,మిథున్ రెడ్డి|Midhun Reddy
భూమన కరుణాకర్ రెడ్డి,Bhumana Karunakar Reddy,YSRCP,,భూమన కరుణాకర్ రెడ్డి|Bhumana Karunakar Reddy
కురసాల కన్నబాబు,Kurasala Kannababu,YSRCP,,కన్నబాబు|Kurasala Kannababu
వెల్లంపల్లి శ్రీనివాస్,Vellampalli Srinivas,YSRCP,,వెల్లంపల్లి శ్రీనివాస్|Vellampalli Srinivas
గడికోట శ్రీకాంత్ రెడ్డి,Gadikota Srikanth Reddy,YSRCP,,గడికోట శ్రీకాంత్ రెడ్డి|Gadikota Srikanth Reddy
పోతిన మహేష్,Pothina Mahesh,YSRCP,,పోతిన మహేష్|Pothina Mahesh
వైఎస్ షర్మిల,Y. S. Sharmila,INC,,వైఎస్ షర్మిల|YS Sharmila
కె. రామకృష్ణ,K. Ramakrishna,CPI,,సీపీఐ రామకృష్ణ|CPI Ramakrishna
వి. శ్రీనివాసరావు,V. Srinivasa Rao,CPM,,సీపీఎం శ్రీనివాసరావు|CPM Srinivasa Rao
"""
if not os.path.exists(LEADERS):
    open(LEADERS, "w", encoding="utf-8-sig").write(STARTER)
    print("Wrote a starting leaders.csv to Drive; edit it any time.")
with open(LEADERS, encoding="utf-8-sig") as f:
    leaders = list(csv.DictReader(f))

def read(p):
    if not os.path.exists(p): return []
    with open(p, encoding="utf-8-sig") as f: return list(csv.DictReader(f))
def append(p, cols, rows):
    new = not os.path.exists(p)
    with open(p, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        if new: w.writeheader()
        w.writerows(rows)

searched = {(r["query"], r["start"], r["end"]) for r in read(SEARCHED)}
seen = {r["video_id"] for r in read(FOUND)}
if os.path.exists(QUEUE): seen |= set(open(QUEUE).read().split())

class Stop(Exception): pass
blocks = 0
n_search = n_new = 0
def search(leader, query, s, e):
    global blocks, n_search, n_new
    key = (query, s.isoformat(), e.isoformat())
    if key in searched: return
    while True:
        try:
            res = search_window(query, *key[1:]); blocks = 0; break
        except Exception as ex:
            if "not a bot" in str(ex) or "Sign in to confirm" in str(ex):
                blocks += 1
                if blocks >= 3: raise Stop()
                print(f"\nYouTube says 'not a bot'. Waiting {BLOCK_WAIT // 60} min."); time.sleep(BLOCK_WAIT)
            else:
                print("\nsearch failed, will retry next run:", query, key[1], str(ex)[:120]); time.sleep(30); return
    time.sleep(random.uniform(*SEARCH_PAUSE))
    n_search += 1
    new = [r for r in res if r["video_id"] not in seen]
    for r in new: seen.add(r["video_id"])
    append(FOUND, ["video_id", "title", "channel", "approx_date", "leader", "query", "window_start"],
           [{**r, "leader": leader, "query": query, "window_start": key[1]} for r in new])
    if new:
        with open(QUEUE, "a") as f: f.write("\n" + "\n".join(r["video_id"] for r in new))
    n_new += len(new)
    if len(res) >= SEARCH_N and (e - s).days > 1:      # full page: look again in smaller pieces
        mid = s + (e - s) // 2
        search(leader, query, s, mid); search(leader, query, mid, e)
    append(SEARCHED, ["leader", "query", "start", "end", "results"],
           [{"leader": leader, "query": query, "start": key[1], "end": key[2], "results": len(res)}])
    searched.add(key)

today = dt.date.today()
try:
    for w in range(WEEKS_BACK):
        e = today - dt.timedelta(days=7 * w); s = e - dt.timedelta(days=7)
        for L in leaders:
            for q in [x.strip() for x in L["search"].split("|") if x.strip()]:
                search(L["name_en"], q, s, e)
        print(f"\rweek of {s}: done | searches {n_search}  new videos {n_new}  total found {len(seen)}   ", end="")
    print("\nAll weeks searched. Now run cell 4.")
except Stop:
    print("\nYouTube blocked 3 times in a row. Stopping; run this cell again later. Cell 4 can already use what was found.")
