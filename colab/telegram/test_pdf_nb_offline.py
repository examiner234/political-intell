"""Runs telegram_news.ipynb (the PDF downloader) against a fake Telegram. Run: python3 test_pdf_nb_offline.py
Checks: private groups are listed, typed numbers pick chats, only the last 30 days, newest first,
non-PDF files are counted but not downloaded, Enter reuses the picks, a rerun downloads nothing again."""
import ast
import asyncio
import builtins
import json
import os
import shutil
import tempfile
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS

from telethon import errors
from telethon.tl import types as T

HERE = os.path.dirname(os.path.abspath(__file__))
NB = json.load(open(os.path.join(HERE, "telegram_news.ipynb"), encoding="utf-8"))
CELLS = ["".join(c["source"]) for c in NB["cells"] if c["cell_type"] == "code"]
NOW = datetime.now(timezone.utc)


def doc(i, name, mime, size=3_000_000):
    return T.MessageMediaDocument(document=T.Document(id=i, access_hash=1, file_reference=b"", date=NOW, mime_type=mime,
                                  size=size, dc_id=1, attributes=[T.DocumentAttributeFilename(file_name=name)]))


class Fake:
    def __init__(self):
        self.chats = [
            T.Channel(id=11, title="Papers group", photo=T.ChatPhotoEmpty(), date=NOW, megagroup=True, username=None),
            T.Channel(id=12, title="E-paper channel", photo=T.ChatPhotoEmpty(), date=NOW, broadcast=True, username="epapers"),
            T.Chat(id=13, title="Old basic group", photo=T.ChatPhotoEmpty(), participants_count=3, date=NOW, version=1),
            T.User(id=14, first_name="Friend"),
        ]
        self.msgs = {}
        for c in self.chats:
            ms = []
            for k in range(1, 61):            # one file a day for 60 days; id 60 is today
                d = NOW - timedelta(days=60 - k, hours=1)
                if k % 7 == 0:
                    media = doc(c.id * 100 + k, f"notes_{k}.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
                else:
                    media = doc(c.id * 100 + k, "Eenadu.pdf" if k % 2 else "", "application/pdf")
                ms.append(T.Message(id=k, peer_id=T.PeerChannel(c.id), date=d, message="" if k % 3 else "Today's paper",
                                    media=media, from_id=T.PeerUser(555)))
            self.msgs[c.id] = ms
        self.downloads = []
        self.flood = True

    async def iter_dialogs(self):
        for c in self.chats:
            yield NS(entity=c, name=getattr(c, "title", None) or c.first_name, date=NOW)

    async def iter_messages(self, entity, filter=None, wait_time=None):
        assert filter is T.InputMessagesFilterDocument or isinstance(filter, T.InputMessagesFilterDocument)
        for m in sorted(self.msgs[entity.id], key=lambda m: -m.id):       # newest first, like Telegram
            if self.flood and entity.id == 12 and m.id == 50:
                self.flood = False
                raise errors.FloodWaitError(request=None, capture=0)
            yield m

    async def download_media(self, m, file=None):
        self.downloads.append(m.id)
        open(file, "wb").write(b"%PDF fake")
        return file


def run(g, cells):
    async def go():
        for src in cells:
            r = eval(compile(src, "<cell>", "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT), g)
            if asyncio.iscoroutine(r):
                await r
    asyncio.run(go())


def main():
    work = tempfile.mkdtemp()
    os.chdir(work)
    settings, storage, login, pick, download, summary, logout = CELLS[1:8]
    for src in CELLS[1:]:
        compile(src, "<cell>", "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
    fake = Fake()
    real_sleep, real_input = asyncio.sleep, builtins.input

    async def fast(s, *a):
        await real_sleep(0)
    asyncio.sleep = fast

    answers = iter(["9", "1, 2"])          # a bad number first, then chats 1 and 2
    builtins.input = lambda prompt="": next(answers)
    g = {"__name__": "__main__"}
    run(g, [settings, storage])
    g["client"], g["errors"] = fake, errors
    run(g, [pick])
    assert [c["title"] for c in g["CHATS"]] == ["Papers group", "E-paper channel", "Old basic group"]
    assert [c["title"] for c in g["PICKED"]] == ["Papers group", "E-paper channel"]
    run(g, [download, summary])
    d = g["DRIVE_DIR"]
    import pandas as pd
    idx = pd.read_csv(os.path.join(d, "pdf_index.csv"))
    # files from the last 30 days: ids 31..60 (id 30 is 30 days + 1 hour old); PDFs are those not divisible by 7
    want = [k for k in range(31, 61) if k % 7]
    assert len(idx) == 2 * len(want), (len(idx), 2 * len(want))
    assert sorted(set(fake.downloads)) == want and fake.downloads[:2] == [60, 59], fake.downloads[:5]
    assert not any(n.endswith(".docx") for n in idx["file_name"])
    assert "555" not in idx.to_csv()
    assert (idx["link"].str.startswith("https://t.me/c/11/") | idx["link"].str.startswith("https://t.me/epapers/")).all()
    for p in idx["pdf_path"]:
        assert os.path.exists(os.path.join(d, p)) and p.endswith(".pdf"), p
    n1 = len(fake.downloads)
    print("run 1:", len(idx), "PDFs; e.g.", idx["pdf_path"].iloc[0])

    # run 2: Enter reuses the picks; nothing is downloaded again
    builtins.input = lambda prompt="": ""
    g2 = {"__name__": "__main__"}
    run(g2, [settings, storage])
    g2["client"], g2["errors"] = fake, errors
    run(g2, [pick, download, summary])
    assert [c["title"] for c in g2["PICKED"]] == ["Papers group", "E-paper channel"]
    assert len(fake.downloads) == n1, (len(fake.downloads), n1)
    print("run 2: picks reused, 0 new downloads")

    builtins.input, asyncio.sleep = real_input, real_sleep
    shutil.rmtree(work)
    print("PDF NOTEBOOK OK")


if __name__ == "__main__":
    main()
