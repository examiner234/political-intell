"""Builds leader_photos.ipynb. Run: python3 build_nb.py"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
cells = []
def md(s): cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})
def code(s): cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})
core = open(os.path.join(HERE, "photo_core.py")).read()

md(r"""
# One reference photo per leader (AP and Telangana)

Gives each leader one photo, with where it came from: our election list (1,879 people: AP and Telangana MLA and MP winners and
runners-up, 2004 to 2024) plus leaders, spokespersons and party office bearers who may never have won (`extra_leaders.csv`: TDP Politburo, AP and Telangana
BJP office bearers and spokespersons, APCC and TPCC office bearers, YSRCP Political Advisory Committee, each with its news source;
and your own `youtube_transcripts/leaders.csv` from Drive if it is there). Add names to that file any time.

**Where the photos come from, in this order**
1. **PRS Legislative Research** MLA and MP pages (prsindia.org, site licence CC BY 4.0). Every sitting MLA and MP has a photo there:
   AP Assembly 2024 and 2019, Telangana Assembly 2023 and 2018, Lok Sabha 2024 and 2019. Each photo is tied to our list by seat and name.
2. **Wikidata / Wikimedia Commons** for leaders PRS doesn't have (runners-up, older leaders), and the Wikipedia link for everyone:
   only when the name matches fully and Wikidata calls the person an Indian politician. The Commons page of each photo is saved, since licences differ per photo.

The Election Commission's affidavit site was not used: it turned our automated browser away.

**How to run:** Runtime > Run all (no GPU needed), allow Google Drive. Step 1 does 10 well-known leaders so you can look at the
photos. Step 2 does everyone (about 40 minutes) and skips people already done. It waits between requests and follows each site's robots.txt.

**Results:** a Google Sheet **Leader photos (AP and Telangana)** in your Drive folder `political-intell`, with the photo shown in
the first column, then name, state, party, seat, role, where the photo came from and up to three links (PRS profile, Wikipedia,
Commons or Wikidata). The photo files are in `MyDrive/political-intell/leader_photos/<person id>.jpg`, with `photos.csv` beside them.
The sheet asks once for permission to use your Google account (that's Colab's own sign-in box).
""")

code(r"""
TEST = ["KCR", "KTR", "Harish Rao", "Revanth Reddy", "Bandi Sanjay",
        "Chandrababu Naidu", "Jagan Mohan Reddy", "Pawan Kalyan", "Nara Lokesh", "Botcha Satyanarayana"]
""")

code("%%writefile photo_core.py\n" + core)

code(r"""
import os, sys, csv, time, json, urllib.request, urllib.parse, urllib.robotparser
sys.path.insert(0, "."); import importlib, photo_core as P; importlib.reload(P)
from google.colab import drive
drive.mount("/content/drive")
OUT = "/content/drive/MyDrive/political-intell/leader_photos"; os.makedirs(OUT, exist_ok=True)
RAW = "https://raw.githubusercontent.com/examiner234/political-intell/claude/project-thread-wj7aur/colab/leader_photos/data/"
UA = "political-intell-research/0.1 (Colab notebook)"
def tsv(name, sep="\t"): return list(csv.DictReader(urllib.request.urlopen(RAW + name).read().decode("utf-8-sig").splitlines(), delimiter=sep))
PEOPLE, CONTESTS = tsv("people.tsv"), tsv("contests.tsv")
for p in PEOPLE: p["role"], p["lists"], p["list_link"] = "", "Election results", ""
# Leaders and spokespersons who may never have won: our extra list, plus your own leaders.csv from the YouTube notebook if it is in Drive
EXTRA = tsv("extra_leaders.csv", ",")
mine = "/content/drive/MyDrive/political-intell/youtube_transcripts/leaders.csv"
if os.path.exists(mine):
    EXTRA += [{"name": r.get("name_en", ""), "party": r.get("party", ""), "role": r.get("role", ""), "state": "Andhra Pradesh",
               "list": "Your leaders.csv (YouTube notebook)", "list_url": ""}
              for r in csv.DictReader(open(mine, encoding="utf-8-sig"))]
n = 0
for e in EXTRA:
    if not e["name"]: continue
    p = P.find_leader(e["name"], PEOPLE)
    if p is not None:
        if e["role"] and e["role"] not in p["role"]: p["role"] = "; ".join(x for x in [p["role"], e["role"]] if x)
        if e["list"] not in p["lists"]: p["lists"] += "; " + e["list"]
        p["list_link"] = p["list_link"] or e.get("list_url", ""); continue
    n += 1
    PEOPLE.append({"person_id": f"X-{n:04d}", "name": e["name"], "state": e["state"], "latest_party": e["party"],
                   "latest_constituency": "", "times_won": "0", "role": e["role"] or "Leader / spokesperson",
                   "lists": e["list"], "list_link": e.get("list_url", "")})
BY_ID = {p["person_id"]: p for p in PEOPLE}
print(n, "leaders, spokespersons and party office bearers added who are not in the election list")
print(len(PEOPLE), "people,", len(CONTESTS), "contests")

_robots = {}
def allowed(url):
    host = urllib.parse.urlsplit(url).netloc
    if host.endswith(("wikidata.org", "wikimedia.org")): return True   # Wikimedia's public API, used at its published polite pace
    if host not in _robots:
        rp = urllib.robotparser.RobotFileParser(f"https://{host}/robots.txt")
        try: rp.read()
        except Exception: rp = None
        _robots[host] = rp
    return _robots[host] is None or _robots[host].can_fetch(UA, url)

SAFE = lambda u: urllib.parse.quote(u, safe=":/?&=%+,()")
def get(url, tries=3, pause=1.0):
    if not allowed(url): raise PermissionError("robots.txt says no: " + url)
    url = SAFE(url)
    for k in range(tries):
        try:
            time.sleep(pause)
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30).read()
        except Exception as e:
            if k == tries - 1: raise
            time.sleep(5 * (k + 1))
""")

code(r"""
# 1. PRS: read the MLA and MP lists once and tie each photo to our people
PRS_MLA = [("Andhra Pradesh", "andhra-pradesh", 16, "Assembly 2024"), ("Andhra Pradesh", "andhra-pradesh", 15, "Assembly 2019"),
           ("Telangana", "telangana", 3, "Assembly 2023"), ("Telangana", "telangana", 2, "Assembly 2018")]
PRS_MP = [("18-lok-sabha", "Lok Sabha 2024"), ("17-lok-sabha", "Lok Sabha 2019")]
idx_path = f"{OUT}/prs_index.json"
if os.path.exists(idx_path):
    PRS = json.load(open(idx_path))
else:
    PRS = {}
    for state, slug, term, election in PRS_MLA:
        cards = P.parse_cards(get(f"https://prsindia.org/mlatrack?state={state}&assembly_term={term}").decode("utf-8", "ignore"))
        for c, pid, how in P.match(cards, CONTESTS, state, election):
            PRS.setdefault(pid, {"photo": c["photo"], "page": c["profile"], "source": f"PRS MLA {state} {election}", "how": how})
        print(state, election, len(cards), "photos on the page")
    for slug, election in PRS_MP:
        cards, page = [], 1
        while page < 120:
            got = P.parse_cards(get(f"https://prsindia.org/mptrack?slug1={slug}&page={page}&per-page=9").decode("utf-8", "ignore"))
            new = [c for c in got if c["photo"] not in {x["photo"] for x in cards}]
            if not new: break
            cards += new; page += 1
        for state in ["Andhra Pradesh", "Telangana"]:
            for c, pid, how in P.match(cards, CONTESTS, state, election):
                PRS.setdefault(pid, {"photo": c["photo"], "page": c["profile"], "source": f"PRS MP {election}", "how": how})
        print(slug, len(cards), "MP photos read")
    json.dump(PRS, open(idx_path, "w"))
print(len(PRS), "of our people have a PRS photo")
""")

code(r"""
# 2. Wikidata: Wikipedia page, and a Commons photo for people PRS doesn't have
def wikidata(name):
    q = urllib.parse.urlencode({"action": "wbsearchentities", "search": name, "language": "en", "limit": 5, "format": "json"})
    for h in json.loads(get("https://www.wikidata.org/w/api.php?" + q, pause=0.5))["search"]:
        d = (h.get("description") or "").lower()
        if "politician" in d and "india" in d and P.query_score(name, h.get("label", ""))[0] == 1.0:
            ent = json.loads(get(f"https://www.wikidata.org/wiki/Special:EntityData/{h['id']}.json", pause=0.5))["entities"][h["id"]]
            out = {"qid": h["id"], "wiki": "", "commons": "", "commons_page": ""}
            t = ent.get("sitelinks", {}).get("enwiki", {}).get("title")
            if t: out["wiki"] = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(t.replace(" ", "_"))
            img = ent.get("claims", {}).get("P18")
            if img:
                f = img[0]["mainsnak"]["datavalue"]["value"].replace(" ", "_")
                out["commons"] = f"https://commons.wikimedia.org/wiki/Special:FilePath/{urllib.parse.quote(f)}?width=500"
                out["commons_page"] = f"https://commons.wikimedia.org/wiki/File:{urllib.parse.quote(f)}"
            return out
    return {}

csv_path = f"{OUT}/photos.csv"
FIELDS = ["person_id", "name", "state", "party", "seat", "role", "lists", "list_link", "times_won", "photo_source", "photo_url",
          "link_1", "link_2", "link_3", "drive_file", "match"]
DONE = {r["person_id"]: r for r in csv.DictReader(open(csv_path))} if os.path.exists(csv_path) else {}
def save_csv():
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerows(DONE.values())

def photo_for(p):
    pid = p["person_id"]
    if pid in DONE: return DONE[pid]
    prs = PRS.get(pid, {})
    try: wd = wikidata(p["name"])
    except Exception as e: wd = {}; print("wikidata", p["name"], str(e)[:80])
    if prs: url, src, how = SAFE(prs["photo"]), prs["source"], prs["how"]
    elif wd.get("commons"): url, src, how = wd["commons"], f"Wikimedia Commons ({wd['qid']})", "name"
    else: url, src, how = "", "", ""
    if url:
        try: open(f"{OUT}/{pid}.jpg", "wb").write(get(url))
        except Exception as e: print("photo failed", p["name"], str(e)[:80]); url = src = ""
    links = [x for x in [prs.get("page"), wd.get("wiki"), wd.get("commons_page") or (f"https://www.wikidata.org/wiki/{wd['qid']}" if wd.get("qid") else "")] if x]
    DONE[pid] = {"person_id": pid, "name": p["name"], "state": p["state"], "party": p["latest_party"], "seat": p["latest_constituency"],
                 "role": p.get("role", ""), "lists": p.get("lists", ""), "list_link": p.get("list_link", ""), "times_won": p["times_won"], "photo_source": src, "photo_url": url,
                 "link_1": (links + ["", "", ""])[0], "link_2": (links + ["", "", ""])[1], "link_3": (links + ["", "", ""])[2],
                 "drive_file": f"political-intell/leader_photos/{pid}.jpg" if url else "", "match": how}
    save_csv(); return DONE[pid]

def show(rows):
    import matplotlib.pyplot as plt, matplotlib.image as mpimg
    rows = [r for r in rows if r and r["photo_url"]][:10]
    if not rows: return
    fig, ax = plt.subplots(1, len(rows), figsize=(2.1 * len(rows), 2.8))
    for a, r in zip(ax if len(rows) > 1 else [ax], rows):
        a.imshow(mpimg.imread(f"{OUT}/{r['person_id']}.jpg")); a.set_title(r["name"][:22] + "\n" + r["photo_source"][:24], fontsize=8); a.axis("off")
    plt.show()

def write_sheet(title="Leader photos (AP and Telangana)"):
    # One Google Sheet in your Drive folder political-intell: the photo itself, then name, party, seat, links
    from google.colab import auth; auth.authenticate_user()
    import gspread, google.auth
    from googleapiclient.discovery import build
    creds, _ = google.auth.default(); gc = gspread.authorize(creds)
    drv = build("drive", "v3", credentials=creds)
    folder = drv.files().list(q="name='political-intell' and mimeType='application/vnd.google-apps.folder' and trashed=false",
                              fields="files(id)").execute()["files"]
    found = drv.files().list(q=f"name='{title}' and mimeType='application/vnd.google-apps.spreadsheet' and trashed=false",
                             fields="files(id)").execute()["files"]
    sh = gc.open_by_key(found[0]["id"]) if found else gc.create(title, folder_id=folder[0]["id"] if folder else None)
    ws = sh.sheet1
    head = ["Photo", "Name", "State", "Party", "Seat", "Role", "From list", "List source", "Times won", "Photo from", "Photo link", "Link 1", "Link 2", "Link 3", "Drive file"]
    rows = [[f'=IMAGE("{r["photo_url"]}")' if r["photo_url"] else "", r["name"], r["state"], r["party"], r["seat"], r.get("role", ""), r.get("lists", ""), r.get("list_link", ""), r["times_won"],
             r["photo_source"], r["photo_url"], r["link_1"], r["link_2"], r["link_3"], r["drive_file"]]
            for r in sorted(DONE.values(), key=lambda r: (r["state"], -int(r["times_won"] or 0), r["name"]))]
    ws.clear(); ws.update([head] + rows, value_input_option="USER_ENTERED")
    ws.resize(rows=len(rows) + 1)
    sh.batch_update({"requests": [{"updateDimensionProperties": {"range": {"sheetId": ws.id, "dimension": "ROWS", "startIndex": 1},
                                                                 "properties": {"pixelSize": 90}, "fields": "pixelSize"}},
                                  {"updateDimensionProperties": {"range": {"sheetId": ws.id, "dimension": "COLUMNS", "startIndex": 0, "endIndex": 1},
                                                                 "properties": {"pixelSize": 80}, "fields": "pixelSize"}}]})
    print("Sheet:", sh.url)
""")

md("## Step 1: ten well-known leaders\nCheck that each picture is the right person.")
code(r"""
rows = []
for q in TEST:
    p = P.find_leader(q, PEOPLE)
    if p is None: print("not in our list:", q); continue
    r = photo_for(p); rows.append(r)
    print(q, "->", p["name"], "|", r["photo_source"] or "no photo found")
show(rows)
write_sheet()
""")

md("## Step 2: everyone (skips photos already saved)")
code(r"""
for i, p in enumerate(PEOPLE, 1):
    photo_for(p)
    if i % 100 == 0: print(i, "checked,", len(DONE), "photos so far")
print(sum(1 for r in DONE.values() if r["photo_url"]), "of", len(PEOPLE), "people have a photo. List:", csv_path)
write_sheet()
""")

nb = {"cells": cells, "metadata": {"colab": {"provenance": []}, "kernelspec": {"name": "python3", "display_name": "Python 3"},
      "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 0}
json.dump(nb, open(os.path.join(HERE, "leader_photos.ipynb"), "w"), indent=1, ensure_ascii=False)
print("wrote", len(cells), "cells")
