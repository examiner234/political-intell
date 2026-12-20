import sys, time, urllib.parse, calendar
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from gnews import http_get, parse_feed
from datetime import datetime, timedelta, timezone
IST=timezone(timedelta(hours=5,minutes=30))
def run(q, ed="en"):
    e={"en":("en-IN","IN","IN:en")}[ed]
    u="https://news.google.com/rss/search?"+urllib.parse.urlencode({"q":q,"hl":e[0],"gl":e[1],"ceid":e[2]})
    try: it=parse_feed(http_get(u, retries=2))
    except Exception as ex: return None, repr(ex)[:80]
    time.sleep(2.2)
    ts=sorted(i["published"] for i in it if i["published"])
    return it, (len(it), ts[0][:16] if ts else "-", ts[-1][:16] if ts else "-")
days=["2023-11-30","2024-06-04","2025-03-12","2025-09-17","2026-08-15"]
for d in days:
    D=datetime.fromisoformat(d); N=(D+timedelta(days=1)).date().isoformat()
    s=int(calendar.timegm((D+timedelta(hours=6)).timetuple())); e2=s+2*3600; e6=s+6*3600
    tests={
     "full day": f"Telangana after:{d} before:{N}",
     "epoch 2h": f"Telangana after:{s} before:{e2}",
     "epoch 6h": f"Telangana after:{s} before:{e6}",
     "iso time 2h": f"Telangana after:{d}T06:00:00 before:{d}T08:00:00",
     "date+time 2h": f'Telangana after:"{d} 06:00" before:"{d} 08:00"',
     "when:2h+before": f"Telangana when:2h before:{N}",
     "when:1d+before": f"Telangana when:1d before:{N}",
    }
    print("==",d, "window for timed tests: 06:00-08:00 / 06:00-12:00 UTC")
    for k,q in tests.items():
        _,r=run(q); print(f"  {k:16s} {r}")
