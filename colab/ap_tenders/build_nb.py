import json
cells = []
def md(s): cells.append({"cell_type":"markdown","metadata":{},"source":s})
def code(s): cells.append({"cell_type":"code","metadata":{},"execution_count":None,"outputs":[],"source":s})

md("""# AP tenders → town works list (Kakinada first)
Public AP eProcurement pages only, no sign-in. Raw pages go to Drive first; the works list is built later.

**Step 1 now:** run the two cells below. Cell 2 maps the tender site from your Colab (the site doesn't open from Claude's cloud) and saves what it sees to Drive `political-intell/tenders/raw/discovery/`. Claude then reads that and adds the download cell.""")

code('''# Cell 1: settings + Drive
ORG = "KAKINADA MUNICIPAL CORPORATION"   # or "ALL" for every AP town later
BASE = "https://tender.apeprocurement.gov.in"
from google.colab import drive
drive.mount("/content/drive")
import os
OUT = "/content/drive/MyDrive/political-intell/tenders/raw"
os.makedirs(OUT + "/discovery", exist_ok=True)
print("saving to", OUT)''')

code('''# Cell 2: test — map the public site (reads only, ~10 pages, slow and polite)
import re, time, json, requests
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
D = OUT + "/discovery"

def get(url):
    try:
        r = S.get(url, timeout=40)
    except Exception as e:
        print("FAIL", url, e); return None
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", urlparse(url).path.strip("/") or "home")[:80]
    open(f"{D}/{name}", "wb").write(r.content)
    print(r.status_code, len(r.content), "bytes", url)
    time.sleep(2)
    return r

report = {"pages": {}, "scripts": {}, "endpoints": set()}
ENDPOINT = re.compile(r"""["']([^"'\\s]*(?:tender|Tender|search|Search|archive|Archive|award|Award|\\.do|\\.json|/api/)[^"'\\s]*)["']""")
for start in [BASE + "/", BASE + "/login.html"]:
    r = get(start)
    if r is None or not r.text: continue
    soup = BeautifulSoup(r.text, "html.parser")
    links = [(a.get_text(" ", strip=True)[:60], urljoin(start, a["href"])) for a in soup.find_all("a", href=True)]
    forms = [{"action": f.get("action"), "method": f.get("method"),
              "fields": [(i.get("name"), i.get("type"), i.get("value")) for i in f.find_all(["input", "select"])]} for f in soup.find_all("form")]
    scripts = [urljoin(start, s["src"]) for s in soup.find_all("script", src=True)]
    report["pages"][start] = {"title": soup.title.string if soup.title else None, "links": links, "forms": forms, "scripts": scripts}
    report["endpoints"] |= set(ENDPOINT.findall(r.text))
    for s in scripts:
        if urlparse(s).netloc == urlparse(BASE).netloc and s not in report["scripts"]:
            js = get(s)
            if js is not None:
                found = sorted(set(ENDPOINT.findall(js.text)))
                report["scripts"][s] = found
                report["endpoints"] |= set(found)

report["endpoints"] = sorted(report["endpoints"])
json.dump(report, open(f"{D}/report.json", "w"), indent=1, ensure_ascii=False)
for p, v in report["pages"].items():
    print("\\n==", p, "|", v["title"])
    for t, u in v["links"]: print("  link:", t, "->", u)
    for f in v["forms"]: print("  form:", f)
print("\\nendpoints seen:", *report["endpoints"][:80], sep="\\n  ")
print("\\nSaved:", D + "/report.json  — tell Claude it's done.")''')

nb = {"cells": cells, "metadata": {"colab": {"provenance": []}, "kernelspec": {"name": "python3", "display_name": "Python 3"}}, "nbformat": 4, "nbformat_minor": 0}
json.dump(nb, open("ap_tenders_ulb.ipynb", "w"), indent=1)
print("ok")
