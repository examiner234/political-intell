"""Offline test of yt_core with a fake YouTube API. Run: python3 test_core.py"""
import csv, json, os, shutil, tempfile, datetime as dt
import yt_core

class FakeYT:
    def __init__(self):
        self.calls = []
        # channel UCaaa has 130 videos, UCbbb (handle @bbb) has 30; v-ids newest first
        self.uploads = {"UUaaa": [f"a{i:03d}" for i in range(130, 0, -1)],
                        "UUbbb": [f"b{i:03d}" for i in range(30, 0, -1)]}
        self.deleted = {"a128"}
        self.quota_after = None

    def chan(self, cid, title):
        return {"id": cid, "snippet": {"title": title},
                "contentDetails": {"relatedPlaylists": {"uploads": "UU" + cid[2:]}}}

    def __call__(self, url, p):
        m = url.rsplit("/", 1)[1]
        self.calls.append((m, dict(p)))
        assert p["key"] == "KEY"
        if self.quota_after is not None and len(self.calls) > self.quota_after:
            return 403, {"error": {"errors": [{"reason": "quotaExceeded"}]}}
        if m == "channels":
            if "id" in p:
                items = [self.chan(c, "Chan " + c) for c in p["id"].split(",") if c in ("UCaaa",)]
                return 200, {"items": items}
            if p.get("forHandle") == "@bbb":
                return 200, {"items": [self.chan("UCbbb", "Chan B")]}
            return 200, {}
        if m == "playlistItems":
            vids = self.uploads[p["playlistId"]]
            start = int(p.get("pageToken", 0))
            page = vids[start:start + p["maxResults"]]
            body = {"items": [{"contentDetails": {"videoId": v}} for v in page]}
            if start + p["maxResults"] < len(vids):
                body["nextPageToken"] = str(start + p["maxResults"])
            return 200, body
        if m == "videos":
            ids = p["id"].split(",")
            assert len(ids) <= 50
            return 200, {"items": [{"id": v, "snippet": {"publishedAt": "2026-12-20T05:00:00Z", "title": "T " + v,
                                                       "channelId": "UC" + v[0] * 3, "channelTitle": "C",
                                                       "tags": ["x", "y"]},
                                    "statistics": {"viewCount": "10", "likeCount": "2", "commentCount": "1"},
                                    "contentDetails": {"duration": "PT1M"}} for v in ids if v not in self.deleted]}
        raise AssertionError(m)

def rows():
    return [{"name": "A", "kind": "news_tv", "region": "AP", "ref": "UCaaa"},
            {"name": "B", "kind": "party", "region": "TG", "ref": "@bbb"},
            {"name": "Gone", "kind": "party", "region": "TG", "ref": "@nobody"}]

def vids(folder):
    with open(os.path.join(folder, "videos.csv"), encoding="utf-8") as f:
        return list(csv.DictReader(f))

d = tempfile.mkdtemp()
try:
    yt = FakeYT()
    log = []
    s = yt_core.Collector("KEY", d, yt, log=log.append).run(rows())
    v = vids(d)
    # first run: 2 pages for A (100 ids, one deleted -> 99), all 30 for B
    assert s["new_videos"] == 129, s
    assert len(v) == len({r["video_id"] for r in v}) == 129
    assert any("NOT FOUND" in l and "@nobody" in l for l in log), log
    assert v[0]["published_ist"] == "2026-12-20 10:30", v[0]
    assert v[0]["tags"] == "x|y"
    assert not any(c[0] == "search" for c in yt.calls)
    first_units = s["units_this_run"]
    print("run 1:", s)

    # second run, nothing new: found channels cached, unfound one retried, one playlist page per channel, no videos call
    yt.calls.clear()
    s = yt_core.Collector("KEY", d, yt, log=log.append).run(rows())
    assert s["new_videos"] == 0, s
    assert [c[0] for c in yt.calls] == ["channels", "playlistItems", "playlistItems"], yt.calls  # unfound @nobody retried
    print("run 2:", s)

    # 60 new uploads on A
    yt.uploads["UUaaa"] = [f"n{i:03d}" for i in range(60, 0, -1)] + yt.uploads["UUaaa"]
    yt.calls.clear()
    s = yt_core.Collector("KEY", d, yt, log=log.append).run(rows())
    assert s["new_videos"] == 60, s
    print("run 3:", s, [c[0] for c in yt.calls])

    # quota hit mid-run: stops cleanly, saves, next run carries on
    yt.uploads["UUbbb"] = ["b100", "b101"] + yt.uploads["UUbbb"]
    yt.uploads["UUaaa"] = ["n999"] + yt.uploads["UUaaa"]
    yt.calls.clear(); yt.quota_after = 1
    s = yt_core.Collector("KEY", d, yt, log=log.append).run(rows())
    assert "quota" in s["stopped"], s
    yt.calls.clear(); yt.quota_after = None
    s = yt_core.Collector("KEY", d, yt, log=log.append).run(rows())
    assert len(vids(d)) == 129 + 60 + 3, len(vids(d))
    print("run 5 after quota stop:", s)

    # budget guard
    st = json.load(open(os.path.join(d, "state.json")))
    total = sum(st["units"].values())
    s = yt_core.Collector("KEY", d, yt, daily_budget=total, log=log.append).run(rows())
    assert "budget" in s["stopped"], s
    print("budget guard:", s)
    print("first run units:", first_units, "| all tests passed")
finally:
    shutil.rmtree(d)
