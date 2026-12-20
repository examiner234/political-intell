# Andhra Jyothy sitemap helpers: parse one day's post sitemap and sort each link
# into state / district / section from the shape of its address.
#
# Every story address looks like
#   https://www.andhrajyothy.com/<year>/<section>[/<sub>]/<english-slug>[-<desk>]-<id>.html
# e.g. /2024/andhra-pradesh/krishna/congress-protest-1215351.html
#      /2024/telangana/hyderabad/kcr-mourns-the-death-of-lasyanandita-anr-1215460.html
#      /2024/videos/abn-videos/nara-lokesh-shankaravam-anr-1215467.html
# (seen in the 2024-02-23 sitemap). The <sub> under andhra-pradesh and telangana is an
# undivided (pre-2014/pre-2016) district. Newer districts show up only at the start of the
# slug (telangana/adilabad/kumaram-bheem-asifabad-...). Mandals are not in the address.
import re
import xml.etree.ElementTree as ET
from collections import Counter

NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
      "image": "http://www.google.com/schemas/sitemap-image/1.1",
      "video": "http://www.google.com/schemas/sitemap-video/1.1",
      "news": "http://www.google.com/schemas/sitemap-news/0.9"}

# Undivided districts as they appear as the folder after the state (seen + expected spellings).
OLD_DISTRICTS = {
    "andhra-pradesh": {
        "ananthapuram": "Anantapur", "anantapur": "Anantapur", "chittoor": "Chittoor",
        "east-godavari": "East Godavari", "guntur": "Guntur", "kadapa": "Kadapa", "ysr-kadapa": "Kadapa",
        "krishna": "Krishna", "kurnool": "Kurnool", "nellore": "Nellore", "prakasam": "Prakasam",
        "srikakulam": "Srikakulam", "visakhapatnam": "Visakhapatnam", "vizianagaram": "Vizianagaram",
        "west-godavari": "West Godavari", "tirupati": "Tirupati", "amaravati": "Amaravati",
    },
    "telangana": {
        "adilabad": "Adilabad", "hyderabad": "Hyderabad", "karimnagar": "Karimnagar", "khammam": "Khammam",
        "mahbubnagar": "Mahabubnagar", "mahabubnagar": "Mahabubnagar", "medak": "Medak",
        "nalgonda": "Nalgonda", "nizamabad": "Nizamabad", "rangareddy": "Ranga Reddy",
        "ranga-reddy": "Ranga Reddy", "warangal": "Warangal",
    },
}
STATE_OF_SECTION = {"andhra-pradesh": "AP", "telangana": "TG"}
SCOPE_OF_SECTION = {"andhra-pradesh": "andhra", "telangana": "telangana", "national": "national",
                    "international": "international", "nri": "international", "editorial": "editorial",
                    "politics": "politics", "elections": "politics"}

# Present-day districts, matched at the start of the slug (several spellings each).
NEW_DISTRICTS = {
    "TG": {
        "Kumuram Bheem Asifabad": ["kumaram-bheem-asifabad", "kumuram-bheem-asifabad", "komaram-bheem-asifabad", "asifabad"],
        "Mancherial": ["mancherial", "mancherial"], "Nirmal": ["nirmal"],
        "Jagitial": ["jagitial", "jagtial"], "Peddapalli": ["peddapalli", "peddapally"],
        "Rajanna Sircilla": ["rajanna-sircilla", "sircilla", "siricilla"],
        "Kamareddy": ["kamareddy"], "Siddipet": ["siddipet"], "Sangareddy": ["sangareddy"],
        "Medchal Malkajgiri": ["medchal-malkajgiri", "medchal", "malkajgiri"], "Vikarabad": ["vikarabad"],
        "Suryapet": ["suryapet"], "Yadadri Bhuvanagiri": ["yadadri-bhuvanagiri", "yadadri", "bhuvanagiri"],
        "Jangaon": ["jangaon", "jangoan", "janagama"], "Hanumakonda": ["hanumakonda", "hanamkonda"],
        "Mahabubabad": ["mahabubabad"], "Mulugu": ["mulugu"],
        "Jayashankar Bhupalpally": ["jayashankar-bhupalpally", "bhupalpally", "bhupalapally"],
        "Bhadradri Kothagudem": ["bhadradri-kothagudem", "kothagudem", "bhadradri"],
        "Nagarkurnool": ["nagarkurnool"], "Wanaparthy": ["wanaparthy"],
        "Jogulamba Gadwal": ["jogulamba-gadwal", "gadwal"], "Narayanpet": ["narayanpet"],
    },
    "AP": {
        "Alluri Sitharama Raju": ["alluri-sitharama-raju", "alluri", "paderu"], "Anakapalli": ["anakapalli"],
        "Parvathipuram Manyam": ["parvathipuram-manyam", "parvathipuram", "manyam"],
        "Kakinada": ["kakinada"], "Konaseema": ["konaseema", "amalapuram"], "Eluru": ["eluru"],
        "NTR": ["ntr-district", "vijayawada"], "Bapatla": ["bapatla"], "Palnadu": ["palnadu", "narasaraopet"],
        "Nandyal": ["nandyal"], "Sri Sathya Sai": ["sri-sathya-sai", "puttaparthi"],
        "Annamayya": ["annamayya", "rayachoti"], "Tirupati": ["tirupati"],
    },
}

# Short web-desk codes seen just before the id (2024-02-23). Print-edition district stories carry none.
# The notebook's first cell lists the most common last words of each day so this list can grow.
DESK_TAGS = {"anr", "pvch", "suchi", "vk", "sri", "siva", "sdr", "avr", "vsl", "vrv", "nag", "psnr",
             "kjr", "pcs", "sgr", "srn", "ssd", "spl", "bsb"}
ID_RE = re.compile(r"-(\d{5,})\.html$")


def slug_tokens(s):
    return [t for t in re.split(r"[^a-z0-9]+", s.lower()) if t]


def to_slug(name):
    return "-".join(slug_tokens(name))


def build_mandal_index(rows, min_len=5):
    """rows: dicts with state, district, mandal. Returns {slug: [(state, district, mandal), ...]}.
    Very short names are left out because they match ordinary English words in slugs."""
    idx = {}
    for r in rows:
        name = re.sub(r"\b(urban|rural)\b", "", r["mandal"], flags=re.I).strip()
        s = to_slug(name)
        if len(s.replace("-", "")) < min_len:
            continue
        idx.setdefault(s, set()).add((r["state"], r["district"], r["mandal"]))
    return {k: sorted(v) for k, v in idx.items()}


def find_in_slug(words, phrases):
    """phrases: {slug_phrase: payload}; returns payloads whose phrase appears as whole words."""
    hay = "-" + "-".join(words) + "-"
    return [v for k, v in phrases.items() if "-" + k + "-" in hay]


def classify(url, mandal_index=None):
    path = re.sub(r"^https?://[^/]+", "", url).split("?")[0]
    parts = [p for p in path.split("/") if p]
    rec = {"url": url, "id": None, "year": None, "section": None, "sub": None, "media": "article",
           "scope": "other", "state": None, "district_old": None, "district_new_hint": None,
           "mandal_hint": None, "desk_tag": None, "slug": None}
    m = ID_RE.search(path)
    if m:
        rec["id"] = int(m.group(1))
    if not parts:
        return rec
    if re.fullmatch(r"\d{4}", parts[0]):
        rec["year"] = int(parts[0])
        parts = parts[1:]
    if not parts:
        return rec
    slug_file = parts[-1]
    folders = parts[:-1]
    slug = re.sub(r"\.html?$", "", slug_file)
    slug = re.sub(r"-\d{5,}$", "", slug)
    words = slug_tokens(slug)
    tags = []
    while len(words) > 2 and words[-1] in DESK_TAGS:
        tags.insert(0, words.pop())
    rec["desk_tag"] = "-".join(tags) or None
    rec["slug"] = slug
    if folders:
        rec["section"] = folders[0]
        rec["sub"] = "/".join(folders[1:]) or None
    sec = rec["section"] or ""
    if sec in ("videos", "video") or "video" in (rec["sub"] or ""):
        rec["media"] = "video"
    elif sec in ("photos", "gallery", "photo-gallery") or "gallery" in sec:
        rec["media"] = "gallery"
    elif sec in ("web-stories", "webstories"):
        rec["media"] = "webstory"
    rec["scope"] = SCOPE_OF_SECTION.get(sec, sec or "other")
    state = STATE_OF_SECTION.get(sec)
    if state:
        rec["state"] = state
        sub0 = (rec["sub"] or "").split("/")[0]
        if sub0:
            rec["district_old"] = OLD_DISTRICTS[sec].get(sub0, sub0.replace("-", " ").title())
    # newer district named at the start of the slug (first 4 words)
    states = [state] if state else ["TG", "AP"]
    head = words[:4]
    for st in states:
        for dist, aliases in NEW_DISTRICTS[st].items():
            if any(find_in_slug(head, {a: 1 for a in aliases})):
                rec["district_new_hint"] = dist
                if not rec["state"] and rec["scope"] in ("politics", "other"):
                    rec["state_hint"] = st
                break
        if rec["district_new_hint"]:
            break
    if mandal_index:
        hits = find_in_slug(words, mandal_index)
        flat = [h for group in hits for h in group if not state or h[0] == state]
        if flat:
            rec["mandal_hint"] = "; ".join(f"{m} ({d}, {s})" for s, d, m in flat[:3])
    return rec


def parse_sitemap(xml_bytes):
    """Returns (kind, rows). kind 'index' gives rows of {'loc','lastmod'} for child sitemaps;
    kind 'urlset' gives one row per page with lastmod, image and video details when present."""
    root = ET.fromstring(xml_bytes)
    tag = root.tag.split("}")[-1]
    if tag == "sitemapindex":
        return "index", [{"loc": (s.findtext("sm:loc", "", NS) or "").strip(),
                          "lastmod": (s.findtext("sm:lastmod", "", NS) or "").strip() or None}
                         for s in root.findall("sm:sitemap", NS)]
    rows = []
    for u in root.findall("sm:url", NS):
        r = {"loc": (u.findtext("sm:loc", "", NS) or "").strip(),
             "lastmod": (u.findtext("sm:lastmod", "", NS) or "").strip() or None}
        # every story carries image:image entries: the photo address and, often, a Telugu caption
        imgs = []
        for img in u.findall("image:image", NS):
            loc = (img.findtext("image:loc", "", NS) or "").strip()
            if not loc or loc.endswith("defaultImg.jpeg"):     # site's placeholder, no real photo
                continue
            cap = (img.findtext("image:title", "", NS) or img.findtext("image:caption", "", NS) or "").strip()
            imgs.append({"url": loc, "caption": cap or None})
        r["images"] = imgs
        r["image_url"] = imgs[0]["url"] if imgs else None
        r["image_caption"] = next((i["caption"] for i in imgs if i["caption"]), None)
        vid = u.find("video:video", NS)
        if vid is not None:
            r["video_title"] = (vid.findtext("video:title", "", NS) or "").strip() or None
            r["video_description"] = (vid.findtext("video:description", "", NS) or "").strip() or None
            r["video_player"] = (vid.findtext("video:player_loc", "", NS) or "").strip() or None
            r["video_content"] = (vid.findtext("video:content_loc", "", NS) or "").strip() or None
            r["video_published"] = (vid.findtext("video:publication_date", "", NS) or "").strip() or None
            r["video_duration"] = (vid.findtext("video:duration", "", NS) or "").strip() or None
        news = u.find("news:news", NS)
        if news is not None:
            r["news_title"] = (news.findtext("news:title", "", NS) or "").strip() or None
            r["news_published"] = (news.findtext("news:publication_date", "", NS) or "").strip() or None
            r["news_keywords"] = (news.findtext("news:keywords", "", NS) or "").strip() or None
        rows.append(r)
    return "urlset", rows


def youtube_id(s):
    m = re.search(r"(?:youtube(?:-nocookie)?\.com/(?:embed/|watch\?v=|v/|shorts/)|youtu\.be/)([A-Za-z0-9_-]{11})", s or "")
    return m.group(1) if m else None


def structure_report(rows):
    """Counts that show how one day's links are laid out."""
    c_shape, c_sec, c_media, c_scope, c_dist, c_desk = Counter(), Counter(), Counter(), Counter(), Counter(), Counter()
    for r in rows:
        sec = r["section"] or "(none)"
        shape = "/".join(["<year>", sec] + (["<" + ("district" if r["state"] else "sub") + ">"] if r["sub"] else []) + ["<slug>-<id>.html"])
        c_shape[shape] += 1
        c_sec[sec + ("/" + r["sub"] if r["sub"] and not r["state"] else "")] += 1
        c_media[r["media"]] += 1
        c_scope[r["scope"]] += 1
        if r["state"]:
            c_dist[f'{r["state"]}: {r["district_old"] or "(state level)"}'] += 1
        c_desk["no desk code" if not r["desk_tag"] else "desk code"] += 1
    return {"shapes": c_shape, "sections": c_sec, "media": c_media, "scope": c_scope,
            "districts": c_dist, "desk_code": c_desk}


# ---------------- Leader names in captions, headlines and slugs ----------------
# Names are compared by their consonant skeleton, so the Telugu caption "పొంగులేటి" and the
# English "Ponguleti" both become "pnglt". Only names whose skeleton is long (4+ consonants) and
# belongs to one person are used, plus a short hand list of well-known short names.
_TE_CONS = dict(zip("కఖగఘఙచఛజఝఞటఠడఢణతథదధనపఫబభమయరఱలళవశషసహ",
                    ["k", "kh", "g", "gh", "n", "c", "ch", "j", "jh", "n", "t", "th", "d", "dh", "n", "t", "th", "d",
                     "dh", "n", "p", "ph", "b", "bh", "m", "y", "r", "r", "l", "l", "v", "s", "s", "s", "h"]))
_TE_VOW = dict(zip("అఆఇఈఉఊఋఎఏఐఒఓఔ", ["a", "aa", "i", "ii", "u", "uu", "ru", "e", "ee", "ai", "o", "oo", "au"]))
_TE_MATRA = dict(zip("ాిీుూృెేైొోౌ", ["aa", "i", "ii", "u", "uu", "ru", "e", "ee", "ai", "o", "oo", "au"]))


def te_to_latin(text):
    out, prev_cons = [], False
    for ch in (text or "").replace("\u200c", "").replace("\u200d", ""):
        if ch in _TE_CONS:
            if prev_cons:
                out.append("a")
            out.append(_TE_CONS[ch]); prev_cons = True
        elif ch in _TE_MATRA:
            out.append(_TE_MATRA[ch]); prev_cons = False
        elif ch == "\u0c4d":          # virama
            prev_cons = False
        elif ch in ("\u0c02", "\u0c01"):  # anusvara
            if prev_cons: out.append("a")
            out.append("m"); prev_cons = False
        elif ch in _TE_VOW:
            if prev_cons: out.append("a")
            out.append(_TE_VOW[ch]); prev_cons = False
        else:
            if prev_cons: out.append("a")
            out.append(ch); prev_cons = False
    if prev_cons:
        out.append("a")
    return "".join(out)


def skeleton(latin):
    s = (latin or "").lower()
    for a, b in (("th", "t"), ("dh", "d"), ("sh", "s"), ("ch", "c"), ("kh", "k"), ("gh", "g"), ("ph", "p"),
                 ("bh", "b"), ("jh", "j"), ("w", "v"), ("z", "j"), ("q", "k"), ("x", "ks"), ("f", "p"), ("m", "n")):
        s = s.replace(a, b)
    s = re.sub(r"[^a-z]", "", s)
    s = re.sub(r"[aeiouyh]", "", s)
    return re.sub(r"(.)\1+", r"\1", s)


# Well-known short names that the skeleton rule would skip as too short. Edit freely.
MANUAL_LEADERS = {
    "K. Chandrashekar Rao": ["కేసీఆర్", "kcr", "కేసీయార్"],
    "K. T. Rama Rao": ["కేటీఆర్", "ktr", "కేటీయార్"],
    "Y. S. Jagan Mohan Reddy": ["జగన్", "jagan", "జగన్‌మోహన్‌రెడ్డి", "జగన్‌రెడ్డి"],
    "N. Chandrababu Naidu": ["చంద్రబాబు", "chandrababu", "babu-naidu"],
    "Anumula Revanth Reddy": ["రేవంత్", "revanth"],
    "Thanneeru Harish Rao": ["హరీశ్‌రావు", "హరీష్‌రావు", "హరీశ్ రావు", "హరీష్ రావు", "harish-rao"],
    "Pawan Kalyan": ["పవన్", "pawan-kalyan", "pawan"],
    "Nara Lokesh": ["లోకేశ్", "లోకేష్", "lokesh"],
    "Y. S. Sharmila": ["షర్మిల", "sharmila", "sarmila"],
    "Kalvakuntla Kavitha": ["కవిత", "kavitha", "kavita"],
    "Bandi Sanjay Kumar": ["బండి సంజయ్", "bandi-sanjay"],
    "G. Kishan Reddy": ["కిషన్‌రెడ్డి", "కిషన్ రెడ్డి", "kishan-reddy"],
}


def build_leader_index(people_rows, stop_names=()):
    """people_rows: dicts with person_id, name, state. stop_names: place names whose skeletons are not
    to be used as person names. Returns (skeleton -> label, manual list)."""
    stop = {skeleton(n) for n in stop_names}
    owners = {}
    for p in people_rows:
        toks = [t for t in re.split(r"[^A-Za-z]+", p["name"]) if len(t) > 1]
        label = f'{p["name"]} ({p["person_id"]})'
        cands = {skeleton(t) for t in toks if len(skeleton(t)) >= 5}          # one long distinctive word
        cands |= {skeleton(a + b) for a, b in zip(toks, toks[1:])}           # two words together
        cands.add(skeleton("".join(toks)))
        for s in cands:
            if len(s) >= 5 and s not in stop:
                owners.setdefault(s, set()).add(label)
    idx = {s: next(iter(v)) for s, v in owners.items() if len(v) == 1}
    by_name = {p["name"]: f'{p["name"]} ({p["person_id"]})' for p in people_rows}
    manual = []
    for name, aliases in MANUAL_LEADERS.items():
        label = by_name.get(name, name)
        for a in aliases:
            manual.append((a, label))
    return idx, manual


def find_leaders(leader_index, te_texts=(), slug_words=()):
    idx, manual = leader_index
    found = []
    te_words = []
    for t in te_texts:
        for w in re.split(r"[\s,.:;!?'\"()\-–—/]+", t or ""):
            if w:
                te_words.append(skeleton(te_to_latin(w)))
    en_words = [skeleton(w) for w in slug_words]
    for words, slack in ((te_words, 2), (en_words, 0)):
        # Telugu words may carry an ending (-కి, -ను, -తో): up to 2 extra consonants after the name.
        # English title words must match exactly.
        for g in words + [a + b for a, b in zip(words, words[1:])]:
            if len(g) < 5:
                continue
            for k in range(len(g), max(4, len(g) - slack - 1), -1):
                if g[:k] in idx:
                    found.append(idx[g[:k]]); break
    joined_te = " ".join(t or "" for t in te_texts)
    joined_slug = "-" + "-".join(slug_words) + "-"
    for alias, label in manual:
        if re.match(r"^[a-z-]+$", alias):
            if "-" + alias + "-" in joined_slug:
                found.append(label)
        elif alias in joined_te:
            found.append(label)
    seen, out = set(), []
    for f in found:
        if f not in seen:
            seen.add(f); out.append(f)
    return out
