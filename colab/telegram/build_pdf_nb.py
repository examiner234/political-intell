"""Builds telegram_news.ipynb: the simple PDF downloader. Run: python3 build_pdf_nb.py
(The earlier full version with post text and place tags is built by build_telegram_nb.py as telegram_posts_full.ipynb.)"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
cells = []
def md(s): cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})
def code(s): cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})

md(r"""
# Telegram PDF downloader

Downloads **every PDF posted in the last 30 days** (change `DAYS` in Settings) from the Telegram channels or
groups you pick (ones you have already joined), newest first, into your Google Drive. No search, no filters:
it just downloads. Analysis comes later.

**What you need once:** your own Telegram `api_id` and `api_hash` from https://my.telegram.org > API development
tools. Best kept in the 🔑 **Secrets** panel on the left as `TG_API_ID` and `TG_API_HASH` (turn on notebook
access); otherwise the notebook asks for them.

**How to run:** Runtime > **Run all**, then answer the boxes that appear under the cells:
1. Allow Google Drive.
2. **Login** (first time only): your phone number, then the code Telegram sends you in the Telegram app,
   and your two-step password if you set one.
3. **Pick**: a numbered list of your channels and groups appears. Type the numbers you want (e.g. `3` or `3,7`)
   and press Enter. Next time, just press Enter to use the same ones again.
4. It downloads, showing each file. If Colab disconnects, Run all again: files already saved are skipped.

**Where files land** (newest first): `MyDrive/political-intell/telegram/pdfs/<chat>/<YYYY-MM-DD>/<original name>.pdf`,
and `pdf_index.csv` lists every PDF (chat, date, file name, size, link, caption).

It never joins anything, never reads member lists, and never saves who posted a file.
""")

code(r"""
!pip -q install telethon
!pip -q install cryptg || echo "cryptg not installed: downloads still work, just slower"
""")

code(r"""
# ---------- Settings (you can leave these as they are) ----------
DAYS = 30               # download PDFs posted in the last 30 days. None = everything, all the way back.
OLDEST_DATE = None      # or a fixed first day instead, e.g. "2025-01-01" (used when set)
ONLY_PDF = True         # False = also download other files (Word, Excel, zip, ...)
MAX_PDF_MB = 500        # skip single PDFs bigger than this
DRIVE_DIR = "/content/drive/MyDrive/political-intell/telegram"
""")

code(r"""
# ---------- Google Drive and helpers ----------
import os, re, json, shutil, asyncio
from datetime import datetime, timedelta, timezone
try:
    from google.colab import drive
    drive.mount("/content/drive")
except Exception:
    DRIVE_DIR = os.path.abspath("political-intell-telegram")
    print("Not in Colab: saving to", DRIVE_DIR)
PDF_DIR = os.path.join(DRIVE_DIR, "pdfs")
os.makedirs(PDF_DIR, exist_ok=True)
INDEX = os.path.join(DRIVE_DIR, "pdf_index.jsonl")
PICKS_FILE = os.path.join(DRIVE_DIR, "picks.json")
LOGIN_FILE = os.path.join(DRIVE_DIR, "telegram_login.txt")
TMP_DIR = "/content/tmp_pdf" if os.path.isdir("/content") else os.path.join(DRIVE_DIR, "_tmp")
os.makedirs(TMP_DIR, exist_ok=True)
IST = timezone(timedelta(hours=5, minutes=30))
if OLDEST_DATE:
    OLDEST_DT = datetime.strptime(OLDEST_DATE, "%Y-%m-%d").replace(tzinfo=IST)
elif DAYS:
    OLDEST_DT = datetime.now(IST) - timedelta(days=DAYS)
else:
    OLDEST_DT = None
print("Downloading files posted since", OLDEST_DT.strftime("%d %b %Y") if OLDEST_DT else "the beginning")

def is_pdf(m):
    f = m.file if getattr(m, "media", None) is not None else None
    if f is None:
        return False
    return (f.mime_type or "").lower() == "application/pdf" or (f.name or "").lower().endswith(".pdf")

def clean(name, fallback):
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", (name or "").strip()).strip(". ") or fallback
    return name[:150]

def load_done():
    done = {}
    if os.path.exists(INDEX):
        for line in open(INDEX, encoding="utf-8"):
            try:
                r = json.loads(line)
            except Exception:
                continue
            if os.path.exists(os.path.join(DRIVE_DIR, r["pdf_path"])):
                done[r["key"]] = r["pdf_path"]
    return done

DONE = load_done()
print("Saving to", DRIVE_DIR, "|", len(DONE), "PDFs already saved")
""")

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
                        flood_sleep_threshold=3600, device_model="Colab PDF downloader")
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
print("Logged in as", me.first_name, "(login saved in your Drive; treat telegram_login.txt like a password)")
""")

code(r"""
# ---------- Pick channels / groups ----------
from telethon.tl.types import Channel, Chat

CHATS = []
async for d in client.iter_dialogs():
    e = d.entity
    if isinstance(e, Channel):
        kind = "channel" if e.broadcast else "group"
    elif isinstance(e, Chat) and not getattr(e, "deactivated", False) and not getattr(e, "migrated_to", None):
        kind = "group"
    else:
        continue                       # one-to-one chats and bots are not listed
    CHATS.append({"id": e.id, "title": d.name or str(e.id), "kind": kind, "entity": e,
                  "username": getattr(e, "username", None) or "",
                  "last": d.date.astimezone(IST).strftime("%d %b %Y") if d.date else "?"})

for i, c in enumerate(CHATS, 1):
    print(f"{i:>3}. [{c['kind']}] {c['title']}   (last message {c['last']})")

saved = json.load(open(PICKS_FILE, encoding="utf-8")) if os.path.exists(PICKS_FILE) else {}
saved_now = [c for c in CHATS if str(c["id"]) in saved]
hint = (" or just press Enter for last time's: " + ", ".join(c["title"] for c in saved_now)) if saved_now else ""
PICKED = []
while not PICKED:
    ans = input(f"\nType the numbers to download, e.g. 3 or 3,7{hint}: ").strip()
    if not ans and saved_now:
        PICKED = saved_now
        break
    nums = [int(x) for x in re.findall(r"\d+", ans)]
    PICKED = [CHATS[n - 1] for n in nums if 1 <= n <= len(CHATS)]
    if not PICKED:
        print("No valid numbers. Try again.")
json.dump({str(c["id"]): c["title"] for c in PICKED}, open(PICKS_FILE, "w", encoding="utf-8"), ensure_ascii=False)
print("Picked:", ", ".join(c["title"] for c in PICKED))
""")

code(r"""
# ---------- Download every PDF, newest first ----------
from telethon.tl.types import InputMessagesFilterDocument

def _link(c, mid):
    if c["username"]:
        return f"https://t.me/{c['username']}/{mid}"
    return f"https://t.me/c/{c['id']}/{mid}" if isinstance(c["entity"], Channel) else ""

async def download_chat(c):
    folder_name = clean(c["username"] or c["title"], str(c["id"]))
    new = have = skipped = failed = 0
    mb = 0.0
    other = {}             # files that are not PDFs, by type, so you can see what else is there
    async for m in client.iter_messages(c["entity"], filter=InputMessagesFilterDocument, wait_time=1):
        if OLDEST_DT and m.date < OLDEST_DT:
            break
        if not is_pdf(m):
            other[(m.file.ext or "?").lower()] = other.get((m.file.ext or "?").lower(), 0) + 1
            if ONLY_PDF:
                continue
        key = f"{c['id']}:{m.id}:{m.document.id}"
        if key in DONE:
            have += 1
            continue
        size_mb = round((m.file.size or 0) / 1e6, 2)
        if size_mb > MAX_PDF_MB:
            skipped += 1
            print(f"   skipped {size_mb:.0f} MB file (over MAX_PDF_MB)")
            continue
        day = m.date.astimezone(IST).strftime("%Y-%m-%d")
        pdf = is_pdf(m)
        name = clean(m.file.name, f"{m.id}{'.pdf' if pdf else (m.file.ext or '')}")
        if pdf and not name.lower().endswith(".pdf"):
            name += ".pdf"
        folder = os.path.join(PDF_DIR, folder_name, day)
        os.makedirs(folder, exist_ok=True)
        dest = os.path.join(folder, name)
        if os.path.exists(dest):
            dest = os.path.join(folder, f"{m.id}_{name}")
        try:
            got = await client.download_media(m, file=os.path.join(TMP_DIR, f"{c['id']}_{m.id}.part"))
            if not got:
                raise RuntimeError("nothing came back")
            shutil.move(got, dest)          # only finished files reach Drive
        except errors.FloodWaitError:
            raise
        except Exception as ex:
            failed += 1
            print(f"   could not download {name}: {type(ex).__name__}")
            continue
        rel = os.path.relpath(dest, DRIVE_DIR)
        rec = {"key": key, "chat": c["title"], "chat_type": c["kind"], "chat_id": c["id"], "date_ist": day,
               "time_ist": m.date.astimezone(IST).strftime("%H:%M"), "message_id": m.id,
               "file_name": m.file.name or name, "size_mb": size_mb, "link": _link(c, m.id),
               "caption": m.message or "", "pdf_path": rel}
        with open(INDEX, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        DONE[key] = rel
        new += 1
        mb += size_mb
        print(f"   {new:>4} new | {mb:8.1f} MB | {day}  {name}")
    if other:
        print("   other (non-PDF) files seen:", ", ".join(f"{k} x{v}" for k, v in sorted(other.items())),
              "" if not ONLY_PDF else "(not downloaded; set ONLY_PDF = False to get them too)")
    return new, have, skipped, failed, mb

for i, c in enumerate(PICKED, 1):
    print(f"\n[{i}/{len(PICKED)}] {c['kind']}: {c['title']}")
    for attempt in range(6):
        try:
            new, have, skipped, failed, mb = await download_chat(c)
            print(f"   done: {new} new PDFs ({mb:.1f} MB), {have} already saved, {skipped} too big, {failed} failed")
            break
        except errors.FloodWaitError as ex:
            print(f"   Telegram asks to wait {ex.seconds}s; waiting, then carrying on.")
            await asyncio.sleep(ex.seconds + 5)
        except (errors.ChannelPrivateError, errors.ChatAdminRequiredError) as ex:
            print("   can't read this one:", type(ex).__name__)
            break
""")

code(r"""
# ---------- Summary and pdf_index.csv ----------
import pandas as pd
if os.path.exists(INDEX):
    df = pd.read_json(INDEX, lines=True, dtype=False).drop_duplicates("key", keep="last")
    df = df.sort_values(["chat", "date_ist", "time_ist"], ascending=[True, False, False])
    df.drop(columns=["key"]).to_csv(os.path.join(DRIVE_DIR, "pdf_index.csv"), index=False, encoding="utf-8-sig")
    print(f"{len(df):,} PDFs in total ({df['size_mb'].sum():,.0f} MB) in {PDF_DIR}")
    print(df.groupby("chat").agg(pdfs=("file_name", "count"), mb=("size_mb", "sum"),
                                 newest=("date_ist", "max"), oldest=("date_ist", "min")).to_string())
else:
    print("No PDFs saved yet. If a chat showed 'done: 0 new PDFs', it had no PDF files in the chosen days.")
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
with open(os.path.join(HERE, "telegram_news.ipynb"), "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
print("wrote telegram_news.ipynb with", len(cells), "cells")
