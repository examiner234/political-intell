"""Offline checks for tg_core.py using real Telethon message objects built by hand. Run: python3 test_tg_core.py"""
import os
from datetime import datetime, timezone

from telethon.tl import types as T

from tg_core import PlaceTagger, extract_links, keyword_hits, message_row

HERE = os.path.dirname(os.path.abspath(__file__))
CH = {"id": 1234, "title": "Test News", "username": "testnews"}


def mk(text, entities=None, media=None, markup=None, **kw):
    return T.Message(id=kw.pop("id", 77), peer_id=T.PeerChannel(1234),
                     date=datetime(2026, 12, 19, 18, 45, tzinfo=timezone.utc), message=text,
                     entities=entities, media=media, reply_markup=markup, **kw)


def test_links():
    text = "గుంటూరులో రైతుల ధర్నా 👉 పూర్తి వార్త: https://example.com/a?x=1). Also www.site.in/b and t.me/somech/5"
    # a word with a hidden link; offsets count UTF-16 units, so use Telethon's own helper
    hidden = "పూర్తి వార్త"
    from telethon.helpers import add_surrogate
    off = len(add_surrogate(text[:text.index(hidden)]))
    ents = [T.MessageEntityTextUrl(offset=off, length=len(add_surrogate(hidden)), url="https://hidden.example/story")]
    page = T.MessageMediaWebPage(webpage=T.WebPage(id=1, url="https://example.com/a?x=1", display_url="example.com/a",
                                                   hash=0))
    # URL button (its class name differs between Telethon versions; the code only reads .rows/.buttons/.url)
    from types import SimpleNamespace as NS
    markup = NS(rows=[NS(buttons=[NS(text="Read", url="https://btn.example/r")])])
    m = mk(text, entities=ents, media=page, markup=markup, views=1500, forwards=12,
           replies=T.MessageReplies(replies=3, replies_pts=0))
    links = extract_links(m)
    assert links == ["https://hidden.example/story", "https://example.com/a?x=1", "https://www.site.in/b",
                     "https://t.me/somech/5", "https://btn.example/r"], links
    row = message_row(m, CH)
    assert row["post_url"] == "https://t.me/testnews/77"
    assert row["date_ist"] == "2026-12-20 00:15:00", row["date_ist"]
    assert row["views"] == 1500 and row["forwards"] == 12 and row["replies"] == 3
    assert row["media"] == "webpage"
    print("links + row ok:", row["links"])


def test_keywords():
    assert keyword_hits("నెల్లూరు\u200cలో వర్షం", ["నెల్లూరు", "Guntur"]) == ["నెల్లూరు"]
    assert keyword_hits("GUNTUR farmers", ["guntur"]) == ["guntur"]
    print("keywords ok")


def test_places():
    tagger = PlaceTagger(open(os.path.join(HERE, "ap_mandals.csv"), encoding="utf-8").read(),
                         extra={"తెనాలి": ("Guntur", "Tenali")})
    cases = [
        ("గుంటూరు జిల్లాలో వర్షాలు", "Guntur", ""),
        ("Heavy rain in Tenali and Ponnur, Guntur district", "Guntur", "Ponnur (Guntur); Tenali (Guntur)"),
        ("తెనాలిలో రోడ్డు ప్రమాదం", "Guntur", "Tenali (Guntur)"),
        ("Gudur MLA visits hospital", "", "Gudur (Kurnool); Gudur (Tirupati)"),  # two districts: both, with a note
        ("Gudur in Tirupati district gets new bus stand", "Tirupati", "Gudur (Tirupati)"),
        ("He said tuni is a word", "", ""),                         # short name, its district not named
        ("Tuni, Kakinada: farmers protest", "Kakinada", "Tuni (Kakinada)"),
        ("Krishna river water levels rise", "", ""),                # river, not the district
        ("A.Konduru and A Konduru both match", "NTR", "A.Konduru (NTR)"),
    ]
    for text, want_d, want_m in cases:
        got = tagger.tag(text)
        assert got["districts"] == want_d, (text, got)
        if want_m is not None:
            assert got["mandals"] == want_m, (text, got)
        print(f"  {text[:45]:45} -> {got}")
    print("places ok")


if __name__ == "__main__":
    test_links()
    test_keywords()
    test_places()
    print("ALL OK")
