"""Helpers for the Telegram news notebook: links, message rows, keyword hits and AP place tags.

Pure functions only (no login, no network), so they can be tested offline. The notebook
copies this file into a cell, so Colab needs nothing else from the repo.
"""
import csv
import io
import re
import unicodedata
from datetime import timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
TELUGU = "\u0C00-\u0C7F"

# ---------------------------------------------------------------- links
_URL_RE = re.compile(r"(?:https?://|www\.|(?<![\w@./])t\.me/)[^\s<>\"'«»“”‘’]+", re.I)
_TRAIL = ".,;:!?)]}'\"…।"


def _clean_url(u):
    u = u.strip().rstrip(_TRAIL)
    if u.lower().startswith(("www.", "t.me/")):
        u = "https://" + u
    return u


def extract_links(msg):
    """All links in a Telethon message: hidden links on words, plain links, link preview, buttons."""
    found = []
    try:
        for ent, txt in msg.get_entities_text() or []:
            url = getattr(ent, "url", None)          # MessageEntityTextUrl: link hidden behind words
            if url:
                found.append(url)
            elif type(ent).__name__ == "MessageEntityUrl":
                found.append(txt)
    except Exception:
        pass
    found += _URL_RE.findall(msg.message or "")
    page = getattr(getattr(msg, "media", None), "webpage", None)
    if getattr(page, "url", None):
        found.append(page.url)
    markup = getattr(msg, "reply_markup", None)
    for row in getattr(markup, "rows", None) or []:
        for b in getattr(row, "buttons", None) or []:
            if getattr(b, "url", None):
                found.append(b.url)
    out, seen = [], set()
    for u in found:
        u = _clean_url(u)
        if u and u not in seen:
            seen.add(u)
            out.append(u)
    return out


# ---------------------------------------------------------------- message -> row
def media_kind(msg):
    m = getattr(msg, "media", None)
    if m is None:
        return ""
    name = type(m).__name__.replace("MessageMedia", "").lower()
    if name == "document":
        f = getattr(msg, "file", None)
        mime = (getattr(f, "mime_type", "") or "") if f else ""
        if mime.startswith("video"):
            return "video"
        if mime.startswith("audio"):
            return "audio"
        if mime.startswith("image"):
            return "image"
        return "document"
    return name                                     # photo, webpage, poll, geo, ...


def message_row(msg, ch):
    """One CSV row for one post. ch = dict(id, title, username, kind).

    No sender is saved: no name, user id or phone number, also for posts in groups."""
    d = msg.date
    text = msg.message or ""
    fwd = getattr(msg, "fwd_from", None)
    fwd_from = ""
    if fwd is not None:                 # only a source channel's id; never a person's name or id
        pid = getattr(fwd, "from_id", None)
        fwd_from = f"channel:{pid.channel_id}" if getattr(pid, "channel_id", None) else "other"
    replies = getattr(msg, "replies", None)
    f = getattr(msg, "file", None) if getattr(msg, "media", None) is not None else None
    user = ch.get("username") or ""
    return {
        "source_type": ch.get("kind", "channel"),
        "channel_id": ch["id"],
        "channel": ch.get("title", ""),
        "channel_username": user,
        "message_id": msg.id,
        "post_url": f"https://t.me/{user}/{msg.id}" if user else "",
        "date_utc": d.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "date_ist": d.astimezone(IST).strftime("%Y-%m-%d %H:%M:%S"),
        "text": text,
        "links": " ".join(extract_links(msg)),
        "views": getattr(msg, "views", None),
        "forwards": getattr(msg, "forwards", None),
        "replies": getattr(replies, "replies", None) if replies else None,
        "edited_utc": msg.edit_date.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        if getattr(msg, "edit_date", None) else "",
        "album_id": getattr(msg, "grouped_id", None) or "",
        "forwarded_from": fwd_from,
        "media": media_kind(msg),
        "media_size_mb": round(f.size / 1e6, 2) if f is not None and getattr(f, "size", None) else None,
        "media_path": "",
        "file_name": (getattr(f, "name", None) or "") if f is not None else "",
        "pdf_path": "",
    }


def is_pdf(msg):
    f = getattr(msg, "file", None) if getattr(msg, "media", None) is not None else None
    if f is None:
        return False
    mime = (getattr(f, "mime_type", "") or "").lower()
    name = (getattr(f, "name", "") or "").lower()
    return mime == "application/pdf" or name.endswith(".pdf")


def safe_name(name, fallback):
    """A file name that is safe on Google Drive; keeps Telugu letters."""
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", (name or "").strip()).strip(". ")
    if not name:
        name = fallback
    if not name.lower().endswith(".pdf"):
        name += ".pdf"
    return name[:150]


# ---------------------------------------------------------------- keywords
def norm(s):
    s = unicodedata.normalize("NFC", s or "")
    s = s.replace("\u200c", "").replace("\u200d", "")   # zero-width joiners Telugu sites insert
    return s.casefold()


def keyword_hits(text, keywords):
    t = norm(text)
    return [k for k in keywords if k and norm(k) in t]


# ---------------------------------------------------------------- AP places
# Telugu and English names for the 26 AP districts. Names that are also common words or people
# (Krishna, NTR, Sathya Sai) only count with the word "district" / "జిల్లా".
DISTRICT_NAMES = {
    "Alluri Sitharama Raju": ["Alluri Sitharama Raju district", "ASR district", "అల్లూరి సీతారామరాజు జిల్లా", "అల్లూరి జిల్లా"],
    "Anakapalli": ["Anakapalli", "Anakapalle", "అనకాపల్లి"],
    "Anantapur": ["Anantapur", "Anantapuramu", "Ananthapur", "అనంతపురం", "అనంతపురము"],
    "Annamayya": ["Annamayya district", "అన్నమయ్య జిల్లా"],
    "Bapatla": ["Bapatla", "బాపట్ల"],
    "Chittoor": ["Chittoor", "చిత్తూరు"],
    "East Godavari": ["East Godavari", "తూర్పు గోదావరి", "తూ.గో"],
    "Eluru": ["Eluru", "ఏలూరు"],
    "Guntur": ["Guntur", "గుంటూరు"],
    "Kakinada": ["Kakinada", "కాకినాడ"],
    "Dr. B.R. Ambedkar Konaseema": ["Konaseema", "కోనసీమ"],
    "Krishna": ["Krishna district", "కృష్ణా జిల్లా", "కృష్ణ జిల్లా"],
    "Kurnool": ["Kurnool", "కర్నూలు", "కర్నూల్"],
    "Nandyal": ["Nandyal", "Nandyala", "నంద్యాల"],
    "NTR": ["NTR district", "ఎన్టీఆర్ జిల్లా", "ఎన్టీఆర్‌ జిల్లా"],
    "Palnadu": ["Palnadu", "Palnad", "పల్నాడు"],
    "Parvathipuram Manyam": ["Parvathipuram", "Manyam district", "పార్వతీపురం", "మన్యం జిల్లా"],
    "Prakasam": ["Prakasam", "ప్రకాశం"],
    "SPSR Nellore": ["Nellore", "నెల్లూరు"],
    "Sri Sathya Sai": ["Sri Sathya Sai district", "Satya Sai district", "సత్యసాయి జిల్లా", "శ్రీ సత్యసాయి జిల్లా"],
    "Srikakulam": ["Srikakulam", "శ్రీకాకుళం"],
    "Tirupati": ["Tirupati", "Tirupathi", "తిరుపతి"],
    "Visakhapatnam": ["Visakhapatnam", "Vizag", "Visakha", "విశాఖపట్నం", "విశాఖ"],
    "Vizianagaram": ["Vizianagaram", "Vizianagram", "విజయనగరం"],
    "West Godavari": ["West Godavari", "పశ్చిమ గోదావరి", "ప.గో"],
    "YSR Kadapa": ["Kadapa", "Cuddapah", "YSR district", "కడప", "వైఎస్ఆర్ జిల్లా"],
}


def _variants(name):
    """English spellings for one mandal name: 'A.Konduru' -> 'A.Konduru', 'A Konduru', 'AKonduru'."""
    base = re.sub(r"\s*\((urban|rural|east|west|north|south)\)\s*", "", name, flags=re.I).strip()
    v = {base, base.replace(".", ". ").replace("  ", " "), re.sub(r"\.\s*", " ", base).strip(),
         re.sub(r"\.\s*", "", base)}
    return {x.strip() for x in v if x.strip()}


def _pattern(name):
    esc = re.escape(norm(name)).replace(r"\ ", r"[\s.\-]*")
    if re.search(f"[{TELUGU}]", name):
        # Telugu: no right edge, because case endings attach to the name (గుంటూరులో, నెల్లూరు జిల్లాకు)
        return f"(?<![{TELUGU}]){esc}"
    return rf"(?<![\w]){esc}(?![\w])"


class PlaceTagger:
    """Finds AP district and mandal names in a message.

    Short mandal names (4 letters or fewer, e.g. Kota, Tuni, Gara) only count when the message
    also names that mandal's district, because they are easy to hit by accident.
    extra: {"name as written": ("District", "Mandal or empty")} for Telugu mandal names you add.
    """

    def __init__(self, mandals_csv_text, extra=None):
        self.district_res = []      # (district, compiled regex)
        for d, names in DISTRICT_NAMES.items():
            self.district_res.append((d, re.compile("|".join(_pattern(n) for n in names))))
        self.mandal_res = []        # (district, mandal, regex, short)
        dist_names = {d: {norm(n) for n in ns} for d, ns in DISTRICT_NAMES.items()}
        for r in csv.DictReader(io.StringIO(mandals_csv_text)):
            names = _variants(r["mandal"])
            if {norm(n) for n in names} & dist_names.get(r["district"], set()):
                continue            # mandal named like its district (Guntur, Kurnool): the district tag covers it
            short = max(len(re.sub(r"\W", "", n)) for n in names) <= 4
            self.mandal_res.append((r["district"], r["mandal"],
                                    re.compile("|".join(_pattern(n) for n in sorted(names))), short))
        for name, (d, m) in (extra or {}).items():
            if m:
                self.mandal_res.append((d, m, re.compile(_pattern(name)), False))
            else:
                self.district_res.append((d, re.compile(_pattern(name))))

    def tag(self, text):
        t = norm(text)
        if not t:
            return {"districts": "", "mandals": "", "place_note": ""}
        districts = {d for d, rx in self.district_res if rx.search(t)}
        hits = [(d, m, short) for d, m, rx, short in self.mandal_res if rx.search(t)]
        mandals, notes = [], []
        by_name = {}
        for d, m, short in hits:
            if short and d not in districts:
                continue
            by_name.setdefault(m, []).append(d)
        for m, ds in by_name.items():
            if len(ds) > 1:          # same mandal name in two districts (Gudur, Atmakur, ...)
                named = [d for d in ds if d in districts]
                if len(named) == 1:
                    ds = named
                else:
                    notes.append(f"{m}: in {' / '.join(sorted(ds))}")
            for d in ds:
                mandals.append(f"{m} ({d})")
                if len(ds) == 1:
                    districts.add(d)  # a mandal named on its own also tells us its district
        return {"districts": "; ".join(sorted(districts)), "mandals": "; ".join(sorted(set(mandals))),
                "place_note": "; ".join(notes)}
