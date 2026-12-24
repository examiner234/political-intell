# Cell 2: leader search test (one leader, one week). Uses the functions from cell 1.
import datetime as dt
SEARCH_N = 50   # results asked per search; if a search fills up, cell 3 splits the week into smaller pieces

def search_window(query, start, end):
    """YouTube search for one leader in one date window. approx_date comes from 'x weeks ago', so it is rough."""
    opts = {"extract_flat": True, "quiet": True, "no_warnings": True,
            "extractor_args": {"youtubetab": {"approximate_date": [""]}}}
    if COOKIES_FILE: opts["cookiefile"] = COOKIES_FILE
    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info(f"ytsearch{SEARCH_N}:{query} after:{start} before:{end}", download=False)
    out = []
    for e in info.get("entries") or []:
        if e.get("id"):
            ts = e.get("timestamp")
            out.append({"video_id": e["id"], "title": e.get("title") or "", "channel": e.get("channel") or "",
                        "approx_date": dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d") if ts else ""})
    return out

TEST_LEADER = "చంద్రబాబు"
d = dt.date.today() - dt.timedelta(days=60)
start, end = d.isoformat(), (d + dt.timedelta(days=7)).isoformat()
res = search_window(TEST_LEADER, start, end)
near = sum(1 for r in res if r["approx_date"] and abs((dt.date.fromisoformat(r["approx_date"]) - d).days) <= 14)
print(f"{len(res)} videos for {TEST_LEADER}, {start} to {end}; {near} dated near that week (dates are rough)")
for r in res[:15]:
    print(r["approx_date"], "|", r["channel"], "|", r["title"][:80])
