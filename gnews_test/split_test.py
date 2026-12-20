import sys, time, urllib.parse
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from gnews import http_get, parse_feed
def run(q, hl="en-IN", gl="IN", ceid="IN:en"):
    u="https://news.google.com/rss/search?"+urllib.parse.urlencode({"q":q,"hl":hl,"gl":gl,"ceid":ceid})
    it=parse_feed(http_get(u, retries=2)); time.sleep(2.2); return it
for d,n in (("2024-06-04","2024-06-05"),("2025-03-12","2025-03-13")):
    dt=f" after:{d} before:{n}"
    base=run("Telangana"+dt); allg={i["guid"] for i in base}
    print("==",d,"base Telangana:",len(base))
    te=run("తెలంగాణ"+dt,"te","IN","IN:te"); print("  Telugu edition తెలంగాణ:",len(te)); allg|={i["guid"] for i in te}
    splits=["Hyderabad","Warangal","Karimnagar","Khammam","Nizamabad","Nalgonda","Adilabad","Mahabubnagar","Medak","Siddipet","Sangareddy","Rangareddy",
            "Telangana Congress","Telangana BRS","Telangana BJP","Revanth Reddy","Telangana police","Telangana farmers","Telangana government","Telangana High Court"]
    hits=0
    for s in splits:
        it=run(s+dt); new={i["guid"] for i in it}-allg; allg|={i["guid"] for i in it}
        print(f"  {s:22s} {len(it):3d} items, {len(new):3d} new"); hits+= len(it)>=95
    print("  UNION unique:",len(allg),"| splits at cap:",hits)
