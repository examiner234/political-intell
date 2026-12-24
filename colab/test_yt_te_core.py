import sys, json, io, urllib.error
from yt_dlp.networking.exceptions import HTTPError as YHE
from yt_dlp.networking import Response
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import yt_te_core as c

# pick_track
assert c.pick_track({"subtitles": {"en": [], "te": [1]}, "automatic_captions": {"te-orig": [2]}})[0] == "te_cc"
assert c.pick_track({"subtitles": {"te-IN": [1]}})[1] == "te-IN"
assert c.pick_track({"subtitles": {"en": []}, "automatic_captions": {"te": [], "te-orig": [2]}})[:2] == ("te_auto", "te-orig")
assert c.pick_track({"subtitles": {}, "automatic_captions": {"te": [], "en-orig": []}})[0] == "none"
assert c.pick_track({})[0] == "none"

# json3 in the auto-caption shape (word segs, append-only newline events)
j = {"events": [{"tStartMs": 0, "dDurationMs": 400000, "id": 1, "wpWinPosId": 1},
  {"tStartMs": 1200, "dDurationMs": 3100, "wWinId": 1, "segs": [{"utf8": "నమస్కారం"}, {"utf8": " అందరికీ", "tOffsetMs": 600}]},
  {"tStartMs": 4290, "dDurationMs": 10, "wWinId": 1, "aAppend": 1, "segs": [{"utf8": "\n"}]},
  {"tStartMs": 4300, "dDurationMs": 2500, "segs": [{"utf8": "ముఖ్యమంత్రి మాట్లాడుతూ"}]}]}
r = c.parse_json3(json.dumps(j))
assert r == [{"start": 1.2, "end": 4.3, "text": "నమస్కారం అందరికీ"}, {"start": 4.3, "end": 6.8, "text": "ముఖ్యమంత్రి మాట్లాడుతూ"}], r

# vtt with tags and a repeated rolling line
v = """WEBVTT
Kind: captions
Language: te

00:00:01.200 --> 00:00:04.300 align:start position:0%
నమస్కారం<00:00:01.800><c> అందరికీ</c>

00:00:04.300 --> 00:00:04.310
నమస్కారం అందరికీ

01:02:03.500 --> 01:02:05.000
చివరి &amp; మాట
"""
r = c.parse_vtt(v)
assert r == [{"start": 1.2, "end": 4.3, "text": "నమస్కారం అందరికీ"}, {"start": 3723.5, "end": 3725.0, "text": "చివరి & మాట"}], r

# get_transcript end to end with a fake yt-dlp, including one 429 retry
calls = {"n": 0}
class Resp:
    def __init__(s, t): s.t = t
    def read(s): return s.t.encode()
class FakeYDL:
    def __enter__(s): return s
    def __exit__(s, *a): pass
    def extract_info(s, url, download):
        assert download is False
        return {"id": "abc", "title": "t", "channel": "NTV Telugu", "upload_date": "20261223", "duration": 60,
                "subtitles": {"en": [{"ext": "json3", "url": "x"}]},
                "automatic_captions": {"te": [{"ext": "json3", "url": "tr"}], "te-orig": [{"ext": "vtt", "url": "v"}, {"ext": "json3", "url": "j"}]}}
    def urlopen(s, url):
        assert url == "j", url
        calls["n"] += 1
        if calls["n"] == 1: raise YHE(Response(io.BytesIO(b""), url, {}, status=429))
        return Resp(json.dumps(j))
c._ydl = lambda: FakeYDL()
c.time.sleep = lambda s: None
meta, rows = c.get_transcript("https://youtu.be/abc")
assert meta["source"] == "te_auto" and meta["auto_orig"] == "te-orig" and meta["cc_langs"] == "en" and len(rows) == 2 and calls["n"] == 2
print("all core tests pass")
