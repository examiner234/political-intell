"""Daily YouTube uploads collector (YouTube Data API v3, API key only).

Cheapest pattern: each channel's uploads playlist (UC... -> UU...) read with
playlistItems.list (1 unit per 50 videos), then videos.list for details
(1 unit per 50 videos). search.list is never used.

State lives in a folder (Drive in Colab):
  channels.csv          the list you edit (name, kind, region, ref, ...)
  state.json            resolved channel IDs, last run per channel, units used per Pacific day
  videos.csv            one row per video, never repeated
  runs.jsonl            one line per run
"""
import csv, json, os, time, datetime as dt
from zoneinfo import ZoneInfo

API = "https://www.googleapis.com/youtube/v3/"
PT = ZoneInfo("America/Los_Angeles")   # Google resets the daily quota at midnight Pacific
IST = ZoneInfo("Asia/Kolkata")

FIELDS = ["video_id", "channel_id", "channel_title", "list_name", "kind", "region",
          "published_utc", "published_ist", "title", "description", "duration",
          "live", "language", "tags", "view_count", "like_count", "comment_count",
          "stats_at_utc", "url"]


class QuotaStop(Exception):
    pass


class Collector:
    def __init__(self, key, folder, http_get, daily_budget=9000, first_run_pages=2,
                 max_pages=20, log=print, now=None):
        self.key, self.folder, self.get = key, folder, http_get
        self.daily_budget, self.first_run_pages, self.max_pages = daily_budget, first_run_pages, max_pages
        self.log = log
        self.now = now or (lambda: dt.datetime.now(dt.timezone.utc))
        os.makedirs(folder, exist_ok=True)
        self.state_path = os.path.join(folder, "state.json")
        self.videos_path = os.path.join(folder, "videos.csv")
        self.state = json.load(open(self.state_path)) if os.path.exists(self.state_path) else {}
        self.state.setdefault("channels", {})
        self.state.setdefault("units", {})
        self.state.setdefault("missing", [])   # IDs the API would not return (deleted/private)
        self.known = self._load_known()
        self.used_this_run = 0

    # ---------- quota ----------
    def pt_day(self):
        return self.now().astimezone(PT).date().isoformat()

    def units_today(self):
        return self.state["units"].get(self.pt_day(), 0)

    def call(self, method, params, cost=1):
        if self.units_today() + cost > self.daily_budget:
            raise QuotaStop(f"daily budget of {self.daily_budget} units reached")
        p = dict(params, key=self.key)
        for attempt in range(4):
            status, body = self.get(API + method, p)
            day = self.pt_day()
            self.state["units"][day] = self.state["units"].get(day, 0) + cost
            self.used_this_run += cost
            if status == 200:
                return body
            reason = ""
            try:
                reason = body["error"]["errors"][0]["reason"]
            except Exception:
                pass
            if status == 403 and reason in ("quotaExceeded", "dailyLimitExceeded"):
                raise QuotaStop("Google says today's quota is used up")
            if status in (500, 503) or reason in ("rateLimitExceeded", "userRateLimitExceeded"):
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"{method} failed: HTTP {status} {reason} {json.dumps(body)[:300]}")
        raise RuntimeError(f"{method} kept failing")

    # ---------- files ----------
    def _load_known(self):
        known = set()
        if os.path.exists(self.videos_path):
            with open(self.videos_path, newline="", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    known.add(r["video_id"])
        return known

    def save_state(self):
        # keep 40 days of unit counts
        days = sorted(self.state["units"])[-40:]
        self.state["units"] = {d: self.state["units"][d] for d in days}
        tmp = self.state_path + ".tmp"
        json.dump(self.state, open(tmp, "w"), indent=1, ensure_ascii=False)
        os.replace(tmp, self.state_path)

    def append_videos(self, rows):
        new = [r for r in rows if r["video_id"] not in self.known]
        if not new:
            return 0
        exists = os.path.exists(self.videos_path)
        with open(self.videos_path, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
            if not exists:
                w.writeheader()
            for r in new:
                w.writerow(r)
                self.known.add(r["video_id"])
        return len(new)

    # ---------- channels ----------
    def resolve(self, rows):
        """Find channel ID, title and uploads playlist for each row once; cached in state."""
        ch = self.state["channels"]
        done = lambda ref: ch.get(ref, {}).get("ok")   # names not found are tried again next run (1 unit each)
        todo_ids = [r for r in rows if not done(r["ref"]) and r["ref"].startswith("UC")]
        for i in range(0, len(todo_ids), 50):
            batch = todo_ids[i:i + 50]
            body = self.call("channels", {"part": "snippet,contentDetails",
                                          "id": ",".join(r["ref"] for r in batch), "maxResults": 50})
            found = {it["id"]: it for it in body.get("items", [])}
            for r in batch:
                self._store(r, found.get(r["ref"]))
        for r in rows:
            ref = r["ref"]
            if done(ref) or ref.startswith("UC"):
                continue
            if ref.startswith("@"):
                params = {"forHandle": ref}
            elif ref.startswith("user:"):
                params = {"forUsername": ref[5:]}
            else:
                params = {"forHandle": "@" + ref}
            body = self.call("channels", dict(params, part="snippet,contentDetails"))
            items = body.get("items", [])
            self._store(r, items[0] if items else None)
        self.save_state()
        return [ch[r["ref"]] for r in rows if ch.get(r["ref"], {}).get("ok")]

    def _store(self, row, item):
        if not item:
            self.state["channels"][row["ref"]] = {"ok": False, "ref": row["ref"], "list_name": row["name"]}
            self.log(f"  NOT FOUND on YouTube: {row['name']} ({row['ref']}). Fix its ref in channels.csv.")
            return
        self.state["channels"][row["ref"]] = {
            "ok": True, "ref": row["ref"], "list_name": row["name"],
            "kind": row.get("kind", ""), "region": row.get("region", ""),
            "channel_id": item["id"], "title": item["snippet"]["title"],
            "uploads": item["contentDetails"]["relatedPlaylists"]["uploads"],
            "last_run_utc": None,
        }

    # ---------- uploads ----------
    def new_uploads(self, c):
        """Walk the uploads playlist newest first until we meet videos we already have."""
        first = not c.get("last_run_utc")
        limit = self.first_run_pages if first else self.max_pages
        ids, token, pages = [], None, 0
        while pages < limit:
            params = {"part": "contentDetails", "playlistId": c["uploads"], "maxResults": 50}
            if token:
                params["pageToken"] = token
            body = self.call("playlistItems", params)
            pages += 1
            page_ids = [it["contentDetails"]["videoId"] for it in body.get("items", [])]
            skip = self.known | set(self.state["missing"])
            fresh = [v for v in page_ids if v not in skip and v not in ids]
            ids += fresh
            token = body.get("nextPageToken")
            # stop once a page holds mostly videos we already have
            if not token or (page_ids and len(fresh) < len(page_ids) // 2):
                break
        return ids

    def details(self, ids, c):
        rows, at = [], self.now().strftime("%Y-%m-%dT%H:%M:%SZ")
        for i in range(0, len(ids), 50):
            body = self.call("videos", {"part": "snippet,statistics,contentDetails",
                                        "id": ",".join(ids[i:i + 50]), "maxResults": 50})
            for it in body.get("items", []):
                sn, st, cd = it.get("snippet", {}), it.get("statistics", {}), it.get("contentDetails", {})
                pub = sn.get("publishedAt", "")
                try:
                    ist = dt.datetime.fromisoformat(pub.replace("Z", "+00:00")).astimezone(IST).strftime("%Y-%m-%d %H:%M")
                except Exception:
                    ist = ""
                rows.append({
                    "video_id": it["id"], "channel_id": sn.get("channelId", c["channel_id"]),
                    "channel_title": sn.get("channelTitle", c["title"]), "list_name": c["list_name"],
                    "kind": c.get("kind", ""), "region": c.get("region", ""),
                    "published_utc": pub, "published_ist": ist,
                    "title": sn.get("title", ""), "description": sn.get("description", ""),
                    "duration": cd.get("duration", ""), "live": sn.get("liveBroadcastContent", ""),
                    "language": sn.get("defaultAudioLanguage", sn.get("defaultLanguage", "")),
                    "tags": "|".join(sn.get("tags", [])),
                    "view_count": st.get("viewCount", ""), "like_count": st.get("likeCount", ""),
                    "comment_count": st.get("commentCount", ""), "stats_at_utc": at,
                    "url": "https://www.youtube.com/watch?v=" + it["id"],
                })
        return rows

    def run(self, rows):
        started = self.now()
        summary = {"started_utc": started.strftime("%Y-%m-%dT%H:%M:%SZ"), "channels": 0, "new_videos": 0,
                   "stopped": ""}
        try:
            chans = self.resolve(rows)
            # least recently collected first, so a stopped run carries on fairly next time
            chans.sort(key=lambda c: c.get("last_run_utc") or "")
            for c in chans:
                ids = self.new_uploads(c)
                found = self.details(ids, c) if ids else []
                got = self.append_videos(found)
                gone = set(ids) - {r["video_id"] for r in found}
                self.state["missing"] = (self.state["missing"] + sorted(gone))[-3000:]
                c["last_run_utc"] = self.now().strftime("%Y-%m-%dT%H:%M:%SZ")
                self.save_state()
                summary["channels"] += 1
                summary["new_videos"] += got
                self.log(f"  {c['title'][:40]:40s} +{got}")
        except QuotaStop as e:
            summary["stopped"] = str(e)
            self.log(f"Stopped: {e}. Run again after the quota resets at midnight Pacific time (about 1:30 PM IST); it carries on where it stopped.")
        finally:
            self.save_state()
            summary["units_this_run"] = self.used_this_run
            summary["units_today_pt"] = self.units_today()
            with open(os.path.join(self.folder, "runs.jsonl"), "a") as f:
                f.write(json.dumps(summary) + "\n")
        return summary


def read_channels(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("ref") or "").strip()]
    for r in rows:
        r["ref"] = r["ref"].strip()
    return rows
