"""Pure logic for the leader photos notebook: read PRS MLA/MP list pages and tie each photo
to a person in politicians/out/people.tsv. No downloads here."""
import re, difflib

def norm_seat(s):
    s = re.sub(r"\((sc|st)\)", "", str(s).lower())
    return re.sub(r"[^a-z]", "", s)

def _tokens(name):
    t = re.sub(r"[^a-z ]", " ", str(name).lower()).split()
    return [x for x in t if len(x) > 2 and x not in {"shri", "smt", "sri", "dr"}]

def name_score(a, b):
    """Share of the shorter name's words found in the other (spelling-tolerant). 0..1."""
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    if len(ta) > len(tb):
        ta, tb = tb, ta
    hit = sum(1 for x in ta if any(difflib.SequenceMatcher(None, x, y).ratio() >= 0.8 for y in tb))
    return hit / len(ta)

def initials(name):
    return "".join(w[0] for w in re.sub(r"[^A-Za-z ]", " ", name).split()).upper()

def parse_cards(html, base="https://prsindia.org"):
    """Every member card: photo url, name, and all short texts in the card (party, seat, state...)."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    out, seen = [], set()
    for img in soup.find_all("img"):
        src = img.get("src") or img.get("data-src") or ""
        if not re.search(r"(mla_images|profile_image)", src):
            continue
        box = img
        for _ in range(8):
            box = box.parent
            if box is None or box.find(["h3", "h4"]):
                break
        if box is None or not box.find(["h3", "h4"]):
            continue
        name = box.find(["h3", "h4"]).get_text(" ", strip=True)
        a = box.find(["h3", "h4"]).find("a")
        src = src.strip().strip("<>")
        if src.startswith("/"):
            src = base + src
        if (name, src) in seen:
            continue
        seen.add((name, src))
        texts = [t for t in box.stripped_strings if t != name]
        out.append({"name": name, "photo": src, "texts": texts,
                    "profile": (base + a["href"]) if a and a.get("href", "").startswith("/") else (a.get("href") if a else "")})
    return out

def match(cards, contests, state, election):
    """contests: rows with person_id, name, state, constituency, election, result.
    Returns [(card, person_id, how)] for cards tied to a winner of that election in that state."""
    rows = [r for r in contests if r["state"] == state and r["election"] == election and r["result"] == "Won"]
    by_seat = {}
    for r in rows:
        by_seat.setdefault(norm_seat(r["constituency"]), []).append(r)
    out = []
    for c in cards:
        if not any(state.lower() == t.lower() for t in c["texts"]):
            continue
        cand = []
        for t in c["texts"]:
            cand += by_seat.get(norm_seat(t), [])
        best = max(cand, key=lambda r: name_score(c["name"], r["name"]), default=None)
        if best is not None and (name_score(c["name"], best["name"]) >= 0.5 or len(cand) == 1):
            out.append((c, best["person_id"], "seat+name"))
            continue
        best = max(rows, key=lambda r: name_score(c["name"], r["name"]), default=None)
        if best is not None and name_score(c["name"], best["name"]) >= 0.99 and len(_tokens(best["name"])) >= 2:
            out.append((c, best["person_id"], "name"))
    return out

def query_score(q, name):
    """Share of the query's words found in the name, then exact words, then fewer extra words."""
    tq, tn = _tokens(q), _tokens(name)
    if not tq or not tn:
        return (0.0, 0, 0)
    hit = sum(1 for x in tq if any(difflib.SequenceMatcher(None, x, y).ratio() >= 0.85 for y in tn))
    exact = sum(1 for x in tq if x in tn)
    return (hit / len(tq), exact, -len(tn))

def _pick(hits):
    """Several people fit: take the one who won most, if clearly ahead."""
    w = sorted(hits, key=lambda p: -int(p.get("times_won") or 0))
    if len(w) == 1 or int(w[0].get("times_won") or 0) > int(w[1].get("times_won") or 0):
        return w[0]
    return None

def find_leader(query, people):
    """people: rows with person_id, name (and times_won). 'KCR' matches by initials, other text by words."""
    q = query.strip()
    if q.isupper() and 2 <= len(q) <= 5:
        def subseq(q, s):
            it = iter(s)
            return s[:1] == q[:1] and all(ch in it for ch in q)
        for test in (lambda i: i == q, lambda i: subseq(q, i)):
            hits = [p for p in people if test(initials(p["name"]))]
            if hits:
                return _pick(hits)
        return None
    scored = sorted(people, key=lambda p: query_score(q, p["name"]), reverse=True)
    if not scored or query_score(q, scored[0]["name"])[0] < 1.0:
        return None
    top = query_score(q, scored[0]["name"])
    return _pick([p for p in scored if query_score(q, p["name"]) == top])
