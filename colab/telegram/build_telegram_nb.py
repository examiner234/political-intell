"""Builds telegram_news.ipynb. Run: python3 build_telegram_nb.py
The helper code (tg_core.py) and the AP mandal list (ap_mandals.csv) are copied into the notebook,
so Colab needs nothing else from the repo."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
CORE = open(os.path.join(HERE, "tg_core.py"), encoding="utf-8").read()
MANDALS = open(os.path.join(HERE, "ap_mandals.csv"), encoding="utf-8").read()

cells = []
def md(s): cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})
def code(s): cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})

md(r"""
# Telegram news channels downloader (Andhra Pradesh)

Downloads **every PDF** (e-papers and the like) posted in the Telegram channels and groups that **you** pick
from your own Telegram (the ones you have already joined), plus each post's date, text, links, views and forwards, tags each post with the AP districts and mandals it names, and saves
everything to your Google Drive.

**What you need once:** your own Telegram `api_id` and `api_hash`. Get them at https://my.telegram.org >
API development tools (sign in with your phone, fill any app name, e.g. "news reader"). Best place to keep
them: the 🔑 **Secrets** panel on the left in Colab, as `TG_API_ID` and `TG_API_HASH` (turn on notebook
access). If they are not there, the notebook asks for them each run.

**How to run**
1. Runtime > Run all. Allow Google Drive access.
2. **Login** cell: the first time, type your phone number and the code Telegram sends you in the Telegram app
   (and your two-step password if you set one). After that the login is remembered in your Drive.
3. **Pick channels** cell: tick the channels and groups you want from the list of ones you have joined
   (each is marked *channel* or *group*). Use the search
   box. Your ticks are saved, so next time they are already ticked.
4. Run the **Download** and **Save files** cells (Run all does this). Rerun any time: it carries on where it
   stopped and only fetches new posts.

**Where results land:** `MyDrive/political-intell/telegram/`
- `pdfs/<channel>/<YYYY-MM-DD>/<original file name>.pdf`: the PDFs, by the day they were posted (IST).
- `pdf_index.csv`: one row per PDF: channel, date, file name, size, post link, caption.
- `all_channels.csv` / `.parquet`: every post from every picked channel, newest last.
- `channels/<channel>.csv` / `.parquet`: one file per channel.
- `keyword_matches.csv`: only posts with one of your keywords (if you set any).
- `raw/`, `state.json`, `picks.json`: progress files that make resuming work. Don't delete them mid-run.
- `telegram_login.txt`: your login. **Treat it like a password**: anyone with this file can read your Telegram.
  Keep your Drive private; the last cell logs out and deletes it if you want.

Reads only channels and groups you have already joined; never one-to-one chats. It never joins anything,
never reads member lists, and never saves who wrote a post in a group (no names, user IDs or phone numbers):
only the text, date, links and media type. It waits whenever Telegram asks it to slow down.
""")

code(r"""
!pip -q install telethon
!pip -q install cryptg || echo "cryptg not installed: downloads still work, just slower"
""")

code(r"""
# ---------- Settings (edit these) ----------
DATE_FROM = "2026-12-01"   # first day to download (IST)
DATE_TO   = None           # last day (IST), e.g. "2026-12-20"; None = up to now

# Optional: channels to add by @username or t.me link, if they are not in your list or the tick boxes don't show.
EXTRA_CHANNELS = [
    # "@somechannel", "https://t.me/somechannel",
]

# Show channels and groups that have no public @username (private ones you joined by invite) in the pick list?
INCLUDE_PRIVATE = False

# PDFs: the main job. Every PDF in the date range is saved to pdfs/<channel>/<date>/.
DOWNLOAD_PDFS = True
MAX_PDF_MB = 200                 # skip PDFs bigger than this

# Optional, OFF by default: keyword filter, Telugu or English. Nothing is skipped because of it; posts with
# any of these words also go to keyword_matches.csv. Leave the list empty to switch it off.
KEYWORDS = [
    # "గుంటూరు", "Guntur", "రైతు", "farmers",
]

# Places for tagging. Districts are known in Telugu and English; mandals only in English for now.
# Add Telugu spellings of mandals here as {"name as written": ("District", "Mandal")}. Mandal may be "" for a district.
EXTRA_PLACE_NAMES = {
    "తెనాలి": ("Guntur", "Tenali"),
    "మంగళగిరి": ("Guntur", "Mangalagiri"),
}

# Other media (photos/videos) are OFF by default: they are big and slow.
DOWNLOAD_MEDIA = False
MEDIA_TYPES = {"photo"}          # add "video", "document" if you want them
MAX_MEDIA_MB = 5                 # skip files bigger than this

SKIP_EMPTY = True                # skip posts with no text and no links (extra photos of an album)
WAIT_BETWEEN_REQUESTS = 1.0      # seconds between each batch of 100 posts
WAIT_BETWEEN_CHANNELS = 3.0
SAVE_EVERY = 200                 # posts; progress is saved this often

DRIVE_DIR = "/content/drive/MyDrive/political-intell/telegram"
""")

code(r"""
# ---------- Storage: Google Drive in Colab, a local folder elsewhere ----------
import os, json, glob, asyncio, time
from datetime import datetime, timedelta, timezone
try:
    from google.colab import drive
    drive.mount("/content/drive")
except Exception:
    DRIVE_DIR = os.path.abspath("political-intell-telegram")
    print("Not in Colab: saving to", DRIVE_DIR)
RAW_DIR, CH_DIR, MEDIA_DIR, PDF_DIR = (os.path.join(DRIVE_DIR, x) for x in ("raw", "channels", "media", "pdfs"))
for d in (DRIVE_DIR, RAW_DIR, CH_DIR, PDF_DIR):
    os.makedirs(d, exist_ok=True)
PDF_INDEX = os.path.join(DRIVE_DIR, "pdf_index.jsonl")      # one line per saved PDF; pdf_index.csv is made from it
TMP_DIR = "/content/tmp_pdf" if os.path.isdir("/content") else os.path.join(DRIVE_DIR, "..", "tmp_pdf")
os.makedirs(TMP_DIR, exist_ok=True)
STATE_FILE = os.path.join(DRIVE_DIR, "state.json")
PICKS_FILE = os.path.join(DRIVE_DIR, "picks.json")
LOGIN_FILE = os.path.join(DRIVE_DIR, "telegram_login.txt")

def load_json(p, default):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default

def save_json(p, obj):
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)

IST_TZ = timezone(timedelta(hours=5, minutes=30))
FROM_DT = datetime.strptime(DATE_FROM, "%Y-%m-%d").replace(tzinfo=IST_TZ)
TO_DT = (datetime.strptime(DATE_TO, "%Y-%m-%d").replace(tzinfo=IST_TZ) + timedelta(days=1)) if DATE_TO else None
print("Saving to", DRIVE_DIR, "| from", FROM_DT, "| to", TO_DT or "now")
""")

code("# ---------- Helper code (no need to edit; copied from tg_core.py in the repo) ----------\n" + CORE
     + '\n\nAP_MANDALS_CSV = """' + MANDALS + '"""\nTAGGER = PlaceTagger(AP_MANDALS_CSV, EXTRA_PLACE_NAMES)\n'
     + 'print("Place tagger ready:", len(TAGGER.mandal_res), "mandal names,", len(TAGGER.district_res), "district name sets")')

code(r"""
# ---------- Login with your own Telegram account ----------
from getpass import getpass
from telethon import TelegramClient, errors
from telethon.sessions import StringSession

def _secret(name):
    try:
        from google.colab import userdata
        return userdata.get(name)
    except Exception:
        return None

API_ID = _secret("TG_API_ID") or input("api_id (the number from my.telegram.org): ").strip()
API_HASH = _secret("TG_API_HASH") or getpass("api_hash (from my.telegram.org, hidden): ").strip()

_saved = open(LOGIN_FILE).read().strip() if os.path.exists(LOGIN_FILE) else ""
client = TelegramClient(StringSession(_saved), int(API_ID), API_HASH,
                        flood_sleep_threshold=60, device_model="Colab news reader")
await client.connect()
if not await client.is_user_authorized():
    phone = input("Your Telegram phone number with country code, e.g. +9198...: ").strip()
    await client.send_code_request(phone)
    code = input("The login code Telegram just sent you (look in the Telegram app): ").strip()
    try:
        await client.sign_in(phone=phone, code=code)
    except errors.SessionPasswordNeededError:
        await client.sign_in(password=getpass("Your Telegram two-step verification password: "))
    with open(LOGIN_FILE, "w") as f:
        f.write(client.session.save())
    del phone, code
me = await client.get_me()
print("Logged in as", me.first_name, "| login saved in your Drive")
""")

code(r"""
# ---------- Pick channels and groups from your own Telegram ----------
from telethon.tl.types import Channel, Chat

FOUND = []      # channels and groups you have joined (one-to-one chats and bots are left out)
async for d in client.iter_dialogs():
    e = d.entity
    if isinstance(e, Channel):
        kind = "channel" if e.broadcast else "group"
    elif isinstance(e, Chat) and not getattr(e, "deactivated", False) and not getattr(e, "migrated_to", None):
        kind = "group"
    else:
        continue
    user = getattr(e, "username", None) or (e.usernames[0].username if getattr(e, "usernames", None) else None)
    if not user and not INCLUDE_PRIVATE:
        continue
    FOUND.append({"id": e.id, "title": d.name or "", "username": user or "", "entity": e, "kind": kind,
                  "members": getattr(e, "participants_count", None),
                  "last": d.date.astimezone(IST_TZ).strftime("%d %b %Y") if d.date else "?"})
FOUND.sort(key=lambda c: (c["kind"], c["title"].lower()))
print(sum(c["kind"] == "channel" for c in FOUND), "channels and", sum(c["kind"] == "group" for c in FOUND),
      "groups found in your Telegram")

def _label(c):
    who = f"@{c['username']}" if c["username"] else "private"
    mem = f"{c['members']:,} members" if c["members"] else "members ?"
    return f"[{c['kind']}]  {c['title']}  ·  {who}  ·  {mem}  ·  last post {c['last']}"

SAVED_PICKS = load_json(PICKS_FILE, {})
BOXES = []
try:
    import ipywidgets as W
    from IPython.display import display
    try:
        from google.colab import output
        output.enable_custom_widget_manager()
    except Exception:
        pass
    BOXES = [W.Checkbox(value=str(c["id"]) in SAVED_PICKS, description=_label(c), indent=False,
                        layout=W.Layout(width="98%"), style={"description_width": "initial"}) for c in FOUND]
    search = W.Text(placeholder="Search name, @username, channel or group", layout=W.Layout(width="50%"))
    count = W.HTML()
    def _refresh(_=None):
        q = search.value.strip().lower()
        for c, cb in zip(FOUND, BOXES):
            cb.layout.display = "" if (not q or q in _label(c).lower()) else "none"
        count.value = f"&nbsp;<b>{sum(cb.value for cb in BOXES)}</b> ticked"
    def _tick(v):
        def f(_):
            for cb in BOXES:
                if cb.layout.display != "none":
                    cb.value = v
        return f
    def _save(_=None):
        save_json(PICKS_FILE, {str(c["id"]): _label(c) for c, cb in zip(FOUND, BOXES) if cb.value})
        count.value = f"&nbsp;<b>{sum(cb.value for cb in BOXES)}</b> ticked · saved"
    b_all, b_none, b_save = (W.Button(description=t) for t in ("Tick all shown", "Untick all shown", "Save my picks"))
    b_save.button_style = "primary"
    b_all.on_click(_tick(True)); b_none.on_click(_tick(False)); b_save.on_click(_save)
    search.observe(_refresh, "value")
    for cb in BOXES:
        cb.observe(_refresh, "value")
    _refresh()
    display(W.VBox([W.HBox([search, count]), W.HBox([b_all, b_none, b_save]),
                    W.VBox(BOXES, layout=W.Layout(max_height="450px", overflow_y="auto",
                                                  border="1px solid #ccc", padding="4px"))]))
    print("Tick the channels and groups you want, then run the next cell. (Your ticks are saved when you download.)")
except Exception as ex:
    print("Tick boxes could not be shown here:", ex)
    for c in FOUND:
        print(" -", _label(c))
    print("Copy the @usernames you want into EXTRA_CHANNELS in Settings and run again.")
""")

code(r"""
# ---------- Download ----------
from telethon.tl.types import Message
import re, shutil

def _picked():
    out = [c for c, cb in zip(FOUND, BOXES) if cb.value]
    if BOXES:
        save_json(PICKS_FILE, {str(c["id"]): _label(c) for c in out})
    elif SAVED_PICKS:        # no tick boxes: use the picks saved last time
        out = [c for c in FOUND if str(c["id"]) in SAVED_PICKS]
    return out

async def _extras():
    out = []
    for raw in EXTRA_CHANNELS:
        name = raw.strip().split("t.me/")[-1].split("/")[0].lstrip("@").split("?")[0]
        if not name or name.startswith("+") or name == "joinchat":
            print("  skipped", raw, "(invite links are not used)")
            continue
        try:
            e = await client.get_entity(name)
        except Exception as ex:
            print("  could not open", raw, "-", type(ex).__name__)
            continue
        if not isinstance(e, Channel):
            print("  skipped", raw, "(not a channel or group)")
            continue
        if not any(c["id"] == e.id for c in FOUND):
            print("  note:", raw, "is not one you have joined; reading it only if it is public (nothing is joined)")
        out.append({"id": e.id, "title": e.title, "username": e.username or name, "entity": e,
                    "kind": "channel" if e.broadcast else "group"})
    return out

def _flush(path, rows, st, key):
    if rows:
        with open(path, "a", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        rows.clear()
    STATE[key] = st
    save_json(STATE_FILE, STATE)

def _load_pdf_done():
    done = {}
    if os.path.exists(PDF_INDEX):
        with open(PDF_INDEX, encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if os.path.exists(os.path.join(DRIVE_DIR, r["pdf_path"])):
                    done[(r["channel_id"], r["message_id"], r["file_id"])] = r["pdf_path"]
    return done

PDF_DONE = _load_pdf_done()

async def _save_pdf(m, c, row):
    # resume-safe: a PDF is skipped when its (channel, post, file) is already in pdf_index and on Drive
    fid = getattr(getattr(m, "document", None), "id", None) or 0
    k = (c["id"], m.id, fid)
    if k in PDF_DONE:
        return PDF_DONE[k]
    size_mb = row["media_size_mb"] or 0
    if size_mb > MAX_PDF_MB:
        print(f"    skipped a {size_mb:.0f} MB PDF (over MAX_PDF_MB): {row['post_url']}")
        return ""
    chan = re.sub(r"[^\w\-]+", "_", c["username"] or c["title"] or str(c["id"]))[:60]
    folder = os.path.join(PDF_DIR, chan, row["date_ist"][:10])
    os.makedirs(folder, exist_ok=True)
    name = safe_name(row["file_name"], f"{chan}_{m.id}.pdf")
    dest = os.path.join(folder, name)
    if os.path.exists(dest):                      # same name posted twice that day: keep both
        dest = os.path.join(folder, f"{m.id}_{name}")
    tmp = os.path.join(TMP_DIR, f"{c['id']}_{m.id}.part")
    got = await client.download_media(m, file=tmp)
    if not got:
        return ""
    shutil.move(got, dest)                         # only finished files reach Drive
    rel = os.path.relpath(dest, DRIVE_DIR)
    rec = {"channel_id": c["id"], "channel": c["title"], "channel_username": c["username"],
           "source_type": c.get("kind", "channel"), "date_ist": row["date_ist"], "message_id": m.id,
           "file_id": fid, "file_name": row["file_name"] or name, "size_mb": size_mb,
           "post_url": row["post_url"], "caption": row["text"], "pdf_path": rel}
    with open(PDF_INDEX, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    PDF_DONE[k] = rel
    print(f"    PDF {row['date_ist'][:10]}  {name}  ({size_mb} MB)")
    return rel

async def _scan(c, st, key, path, kind, **kw):
    # kind "older": posts before what we already have; "newer": from where we stopped
    rows, n = [], 0
    async for m in client.iter_messages(c["entity"], reverse=True, wait_time=WAIT_BETWEEN_REQUESTS, **kw):
        if not isinstance(m, Message):
            continue
        if TO_DT and m.date > TO_DT:
            break
        if kind == "older":
            st["older_last_id"] = m.id
        else:
            st["last_id"] = m.id
            st["last_date"] = m.date.isoformat()
        st["first_id"] = min(st.get("first_id") or m.id, m.id)
        if getattr(m, "action", None):
            continue
        row = message_row(m, c)
        if DOWNLOAD_PDFS and is_pdf(m):
            row["pdf_path"] = await _save_pdf(m, c, row)
        elif DOWNLOAD_MEDIA and row["media"] in MEDIA_TYPES and (row["media_size_mb"] or 0) <= MAX_MEDIA_MB:
            folder = os.path.join(MEDIA_DIR, key)
            os.makedirs(folder, exist_ok=True)
            hit = glob.glob(os.path.join(folder, f"{m.id}.*"))
            p = hit[0] if hit else await client.download_media(m, file=os.path.join(folder, str(m.id)))
            row["media_path"] = os.path.relpath(p, DRIVE_DIR) if p else ""
        if SKIP_EMPTY and not (row["text"].strip() or row["links"] or row["media_path"] or row["pdf_path"]):
            continue
        rows.append(row)
        n += 1
        if len(rows) >= SAVE_EVERY:
            _flush(path, rows, st, key)
            print(f"    {n} posts so far, up to {row['date_ist']}")
    _flush(path, rows, st, key)
    return n

async def fetch_channel(c):
    key = str(c["id"])
    path = os.path.join(RAW_DIR, f"{key}.jsonl")
    for attempt in range(6):
        st = dict(STATE.get(key) or {})
        st.update(title=c["title"], username=c["username"], kind=c.get("kind", "channel"))
        try:
            n = 0
            if not st.get("last_id"):                     # first time for this channel
                st["from"] = DATE_FROM
                n += await _scan(c, st, key, path, "newer", offset_date=FROM_DT)
            else:
                if DATE_FROM < st.get("from", DATE_FROM):  # you moved DATE_FROM earlier: fill the gap
                    if st.get("older_last_id"):
                        n += await _scan(c, st, key, path, "older", min_id=st["older_last_id"], max_id=st["first_id"])
                    else:
                        n += await _scan(c, st, key, path, "older", offset_date=FROM_DT, max_id=st["first_id"])
                    st["from"] = DATE_FROM
                    st.pop("older_last_id", None)
                    _flush(path, [], st, key)
                n += await _scan(c, st, key, path, "newer", min_id=st["last_id"])
            return n
        except errors.FloodWaitError as ex:
            print(f"    Telegram asks to wait {ex.seconds}s; waiting, then carrying on.")
            await asyncio.sleep(ex.seconds + 5)
        except (errors.ChannelPrivateError, errors.ChannelInvalidError, errors.ChatAdminRequiredError) as ex:
            print("    can't read this one:", type(ex).__name__)
            return 0
    print("    stopped after repeated waits; run again later to continue.")
    return 0

STATE = load_json(STATE_FILE, {})
CHOSEN = {c["id"]: c for c in _picked() + await _extras()}
if not CHOSEN:
    print("Nothing picked. Tick some in the cell above (or fill EXTRA_CHANNELS) and run this cell again.")
for i, c in enumerate(CHOSEN.values(), 1):
    print(f"[{i}/{len(CHOSEN)}] {c['kind']}: {c['title']} (@{c['username'] or 'private'})")
    got = await fetch_channel(c)
    print(f"    {got} new posts")
    await asyncio.sleep(WAIT_BETWEEN_CHANNELS)
print("Download done.")
""")

code(r"""
# ---------- Save files: one per channel + all channels, with keyword and place tags ----------
import re
import pandas as pd

frames = []
for key, st in STATE.items():
    p = os.path.join(RAW_DIR, f"{key}.jsonl")
    if not os.path.exists(p):
        continue
    df = pd.read_json(p, lines=True, dtype=False)
    if df.empty:
        continue
    df = df.drop_duplicates(["channel_id", "message_id"], keep="last").sort_values("date_utc")
    df = df[df["date_ist"] >= DATE_FROM]
    if DATE_TO:
        df = df[df["date_ist"] < (TO_DT.strftime("%Y-%m-%d"))]
    frames.append(df)

if os.path.exists(PDF_INDEX):
    PDFS = pd.read_json(PDF_INDEX, lines=True, dtype=False).drop_duplicates(["channel_id", "message_id", "file_id"], keep="last")
    PDFS = PDFS.sort_values(["date_ist", "channel"])
    PDFS.to_csv(os.path.join(DRIVE_DIR, "pdf_index.csv"), index=False, encoding="utf-8-sig")
    print(f"{len(PDFS):,} PDFs saved in {PDF_DIR} ({PDFS['size_mb'].sum():,.0f} MB); list in pdf_index.csv")
    print(PDFS.groupby("channel")["message_id"].count().sort_values(ascending=False).to_string())

if not frames:
    print("No posts downloaded yet.")
else:
    ALL = pd.concat(frames, ignore_index=True)
    ALL["text"] = ALL["text"].fillna("")
    ALL["keywords"] = ALL["text"].map(lambda t: "; ".join(keyword_hits(t, KEYWORDS)))
    tags = ALL["text"].map(TAGGER.tag)
    for col in ("districts", "mandals", "place_note"):
        ALL[col] = tags.map(lambda d: d[col])
    # the same story posted by several channels
    sig = ALL["text"].map(lambda t: re.sub(r"\W+", "", norm(t))[:300])
    ALL["same_text_channels"] = sig.map(ALL.assign(sig=sig).groupby("sig")["channel_id"].nunique())
    ALL.loc[sig == "", "same_text_channels"] = 1
    for col in ("views", "forwards", "replies", "media_size_mb"):
        ALL[col] = pd.to_numeric(ALL[col], errors="coerce")
    ALL = ALL.sort_values(["date_utc", "channel"]).reset_index(drop=True)

    for cid, df in ALL.groupby("channel_id"):
        name = re.sub(r"[^\w\-]+", "_", (df["channel_username"].iloc[0] or str(cid)))[:60]
        df.to_csv(os.path.join(CH_DIR, f"{name}.csv"), index=False, encoding="utf-8-sig")
        df.to_parquet(os.path.join(CH_DIR, f"{name}.parquet"), index=False)
    ALL.to_csv(os.path.join(DRIVE_DIR, "all_channels.csv"), index=False, encoding="utf-8-sig")
    ALL.to_parquet(os.path.join(DRIVE_DIR, "all_channels.parquet"), index=False)
    if KEYWORDS:
        KW = ALL[ALL["keywords"] != ""]
        KW.to_csv(os.path.join(DRIVE_DIR, "keyword_matches.csv"), index=False, encoding="utf-8-sig")
        print(len(KW), "posts match your keywords")
    print(f"{len(ALL):,} posts from {ALL['channel_id'].nunique()} channels/groups saved to {DRIVE_DIR}")
    print("Posts naming an AP district:", (ALL["districts"] != "").sum())
    print(ALL.groupby("channel")["message_id"].count().sort_values(ascending=False).to_string())
    display(ALL[["date_ist", "source_type", "channel", "text", "districts", "mandals", "views", "post_url"]].tail(10))
""")

code(r"""
# ---------- Optional: log out and delete the saved login ----------
LOG_OUT = False      # set True and run this cell to log this notebook out of your Telegram
if LOG_OUT:
    await client.log_out()
    if os.path.exists(LOGIN_FILE):
        os.remove(LOGIN_FILE)
    print("Logged out; login file deleted.")
""")

nb = {"cells": cells, "metadata": {"colab": {"provenance": []},
      "kernelspec": {"display_name": "Python 3", "name": "python3"},
      "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 0}
with open(os.path.join(HERE, "telegram_posts_full.ipynb"), "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
print("wrote telegram_posts_full.ipynb with", len(cells), "cells")
