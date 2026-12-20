"""Runs telegram_news.ipynb end to end against a fake Telegram (no login, no network).
Checks: channel list (groups and private channels left out), tick boxes, download, a flood wait,
resume (second run fetches only new posts), moving DATE_FROM earlier, and the saved files.
Run: python3 test_notebook_offline.py"""
import ast
import asyncio
import json
import os
import shutil
import tempfile
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS

from telethon import errors
from telethon.tl import types as T

HERE = os.path.dirname(os.path.abspath(__file__))
NB = json.load(open(os.path.join(HERE, "telegram_posts_full.ipynb"), encoding="utf-8"))
CELLS = ["".join(c["source"]) for c in NB["cells"] if c["cell_type"] == "code"]
T0 = datetime(2026, 11, 25, tzinfo=timezone.utc)


def chan(i, user, broadcast=True):
    return T.Channel(id=i, title=f"Chan {i}", photo=T.ChatPhotoEmpty(), date=T0, broadcast=broadcast,
                     megagroup=not broadcast, username=user, participants_count=1000 * i)


TEXTS = ["గుంటూరు జిల్లా తెనాలిలో రైతుల ధర్నా https://news.example/a{n}",
         "Heavy rain in Tuni, Kakinada district. Read: https://news.example/b{n}",
         "రాష్ట్ర బడ్జెట్ పై చర్చ"]


class FakeClient:
    def __init__(self):
        self.chans = [chan(1, "apnews"), chan(2, "telugunews"), chan(3, None), chan(4, "somegroup", False),
                      T.Chat(id=5, title="Family", photo=T.ChatPhotoEmpty(), participants_count=5, date=T0, version=1),
                      T.User(id=6, first_name="Friend")]
        self.msgs = {}
        for c in self.chans:      # one post every 6 hours from 25 Nov, ids 1..n
            grp = getattr(c, "megagroup", False)   # group posts carry a sender and a hidden-name forward
            self.msgs[c.id] = [T.Message(id=k, peer_id=T.PeerChannel(c.id), date=T0 + timedelta(hours=6 * (k - 1)),
                                         message=TEXTS[k % 3].format(n=k), views=None if grp else 10 * k,
                                         forwards=None if grp else k,
                                         from_id=T.PeerUser(987654) if grp else None,
                                         fwd_from=T.MessageFwdHeader(date=T0, from_name="Ramesh Secret") if grp and k % 4 == 0 else None)
                               for k in range(1, 81)]
            for m in self.msgs[c.id]:     # every 5th post is an e-paper PDF; some have no caption
                if m.id % 5 == 0:
                    m.media = T.MessageMediaDocument(document=T.Document(
                        id=c.id * 1000 + m.id, access_hash=1, file_reference=b"", date=m.date,
                        mime_type="application/pdf", size=2_500_000, dc_id=1,
                        attributes=[T.DocumentAttributeFilename(file_name="Eenadu AP: Guntur.pdf")]))
                    if m.id % 10 == 0:
                        m.message = ""
            self.msgs[c.id].insert(5, T.MessageService(id=1000, peer_id=T.PeerChannel(c.id), date=T0,
                                                       action=T.MessageActionChatEditTitle(title="x")))
        self.flood_once = True
        self.calls = []
        self.downloads = 0

    async def iter_dialogs(self):
        for c in self.chans:
            yield NS(entity=c, name=getattr(c, "title", None) or c.first_name, date=self.msgs[c.id][-1].date)

    async def iter_messages(self, entity, reverse=False, wait_time=None, offset_date=None, min_id=0, max_id=0):
        assert reverse
        self.calls.append((entity.id, offset_date, min_id, max_id))
        for m in sorted([m for m in self.msgs[entity.id] if isinstance(m, T.Message)], key=lambda m: m.id):
            if offset_date and m.date <= offset_date:
                continue
            if min_id and m.id <= min_id:
                continue
            if max_id and m.id >= max_id:
                continue
            if self.flood_once and entity.id == 2 and m.id == 30:
                self.flood_once = False
                raise errors.FloodWaitError(request=None, capture=0)
            yield m

    async def download_media(self, m, file=None):
        self.downloads += 1
        with open(file, "wb") as f:
            f.write(b"%PDF-1.4 fake " + str(m.id).encode())
        return file

    async def get_entity(self, name):
        for c in self.chans:
            if c.username == name:
                return c
        raise ValueError("not found")


def run_cells(g, cells):
    async def go():
        for src in cells:
            code = compile(src, "<cell>", "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
            r = eval(code, g)
            if asyncio.iscoroutine(r):
                await r
    asyncio.run(go())


def main():
    work = tempfile.mkdtemp()
    os.chdir(work)
    settings, storage, helper, login, picker, download, save, logout = CELLS[1:9]
    assert "TelegramClient" in login and "iter_dialogs" in picker and "fetch_channel" in download
    # every cell must at least parse with top-level await
    for src in CELLS[1:]:
        compile(src, "<cell>", "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)

    fake = FakeClient()
    real_sleep = asyncio.sleep

    async def fast_sleep(s, *a):
        await real_sleep(0)
    asyncio.sleep = fast_sleep
    g = {"display": lambda *a, **k: None, "__name__": "__main__"}
    # run 1: 1 to 10 Dec, all ticked; EXTRA has the group again and an invite link (skipped)
    run_cells(g, [settings.replace('DATE_TO   = None', 'DATE_TO   = "2026-12-10"')
                  .replace('    # "@somechannel", "https://t.me/somechannel",', '    "@somegroup", "https://t.me/+invite"')
                  .replace("KEYWORDS = [", 'KEYWORDS = ["Tuni",'), storage, helper])
    g["client"] = fake
    g["errors"] = errors
    run_cells(g, [picker])
    found = [c["id"] for c in g["FOUND"]]
    assert found == [1, 2, 4], found                 # public channels + public group; no private ones, no 1:1 chat
    assert [c["kind"] for c in g["FOUND"]] == ["channel", "channel", "group"]
    for cb in g["BOXES"]:
        cb.value = True
    run_cells(g, [download, save])
    d = g["DRIVE_DIR"]
    all1 = __import__("pandas").read_csv(os.path.join(d, "all_channels.csv"))
    assert set(all1["channel_id"]) == {1, 2, 4}
    blob = all1.to_csv()
    assert "987654" not in blob and "Ramesh" not in blob        # no sender id or name from the group
    assert set(all1["source_type"]) == {"channel", "group"}
    assert all1["date_ist"].min() >= "2026-12-01" and all1["date_ist"].max() < "2026-12-11", (all1["date_ist"].min(), all1["date_ist"].max())
    assert all1.duplicated(["channel_id", "message_id"]).sum() == 0
    n1 = len(all1)
    pdfs = __import__("pandas").read_csv(os.path.join(d, "pdf_index.csv"))
    assert len(pdfs) == 3 * 8 and fake.downloads == 24, (len(pdfs), fake.downloads)   # posts 25..64, every 5th
    first = pdfs.iloc[0]
    assert os.path.exists(os.path.join(d, first["pdf_path"])), first["pdf_path"]
    assert first["pdf_path"].startswith("pdfs/apnews/2026-12-0") and first["pdf_path"].endswith("Eenadu AP_ Guntur.pdf"), first["pdf_path"]
    assert all1["pdf_path"].notna().sum() == 24                  # caption-less PDF posts are kept too
    print("PDFs:", len(pdfs), "e.g.", first["pdf_path"])
    print("run 1:", n1, "posts;", all1["date_ist"].min(), "to", all1["date_ist"].max())
    t = all1[all1["text"].str.contains("తెనాలి")].iloc[0]
    assert t["districts"] == "Guntur" and t["mandals"] == "Tenali (Guntur)", t.to_dict()
    has_text = all1["text"].fillna("") != ""
    assert (all1.loc[has_text, "same_text_channels"] == 3).all()   # all three fake sources post the same stories
    assert (all1.loc[~has_text, "same_text_channels"] == 1).all()  # PDFs with no caption are not counted as repeats
    assert os.path.exists(os.path.join(d, "keyword_matches.csv"))
    assert os.path.exists(os.path.join(d, "channels", "apnews.csv"))
    assert json.load(open(os.path.join(d, "picks.json"))).keys() == {"1", "2", "4"}

    # run 2: same settings plus DATE_TO = None -> only newer posts are fetched
    fake.calls.clear()
    g2 = {"display": lambda *a, **k: None, "__name__": "__main__"}
    run_cells(g2, [settings.replace('DATE_FROM = "2026-12-01"', 'DATE_FROM = "2026-11-27"'), storage, helper])
    g2["client"] = fake
    g2["errors"] = errors
    run_cells(g2, [picker])
    assert all(cb.value for cb in g2["BOXES"])                   # picks remembered
    run_cells(g2, [download, save])
    print("run 2 calls:", fake.calls)
    pdfs2 = __import__("pandas").read_csv(os.path.join(d, "pdf_index.csv"))
    assert fake.downloads == 24 + 3 * (len(pdfs2) // 3 - 8), fake.downloads     # old PDFs were not fetched again
    assert pdfs2.duplicated(["channel_id", "message_id", "file_id"]).sum() == 0
    print("PDFs after run 2:", len(pdfs2), "| downloads in total:", fake.downloads)
    older = [c for c in fake.calls if c[3]]
    assert older and all(c[1] is not None for c in older)       # gap before 1 Dec filled with max_id
    newer = [c for c in fake.calls if c[2]]
    assert len(newer) == 3
    all2 = __import__("pandas").read_csv(os.path.join(d, "all_channels.csv"))
    assert all2.duplicated(["channel_id", "message_id"]).sum() == 0
    assert all2["date_ist"].min() < "2026-11-28" and all2["date_ist"].max() > "2026-12-11"
    # posts 1..80 every 6h from 25 Nov 00:00 UTC; from 27 Nov IST onward, per channel
    expect = sum(1 for k in range(1, 81)
                 if (T0 + timedelta(hours=6 * (k - 1))).astimezone(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d") >= "2026-11-27")
    assert len(all2) == 3 * expect, (len(all2), 3 * expect)
    print("run 2:", len(all2), "posts;", all2["date_ist"].min(), "to", all2["date_ist"].max())
    asyncio.sleep = real_sleep
    shutil.rmtree(work)
    print("NOTEBOOK OK")


if __name__ == "__main__":
    main()
