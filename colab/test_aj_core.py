# Checks aj_core against addresses copied from the 2024-02-23 Andhra Jyothy sitemap.
import csv, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aj_core as A

URLS = """
/2024/andhra-pradesh/ananthapuram/a-broken-death-1215349.html
/2024/andhra-pradesh/village-development-with-tdp-bv-1215330.html
/2024/telangana/nalgonda/150-crore-mineral-fund-for-huzurnagar-1215311.html
/2024/telangana/acquisition-of-ceiling-lands-under-narne-estate-1215332.html
/2024/telangana/hyderabad/kcr-mourns-the-death-of-lasyanandita-anr-1215460.html
/2024/telangana/adilabad/kumaram-bheem-asifabad-venkateswara-swami-kalyanam-1215567.html
/2024/telangana/medak/manu-chaudhary-as-siddipet-collector-1215609.html
/2024/andhra-pradesh/ananthapuram/big-shock-for-ycp-in-dharmavaram-1215313.html
/2024/videos/abn-videos/nara-lokesh-shankaravam-anr-1215467.html
/2024/national/congress-cursed-my-caste-1215443.html
/2024/international/gmails-alternative-xmail-is-coming-soon-says-elon-musk-sdr-1215540.html
/2024/editorial/do-not-repeat-those-horrors-1215396.html
/2024/elections/lok-sabha/mamata-banerjee-seat-talks-with-congress-again-sri-1215452.html
/2024/politics/reasons-behind-cantonment-mla-lasya-nanditha-road-accident-nag-1215456.html
/2024/sports/cricket-news/ashwin-creates-history-first-indian-to-complete-100-wickets-against-england-in-tests-vrv-1215502.html
/2024/prathyekam/anand-mahindra-proud-of-class-4-student-who-helped-specially-abled-child-pcs-spl-1215512.html
""".split()
xml = ['<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">']
for i, u in enumerate(URLS):
    xml.append(f'<url><loc>https://www.andhrajyothy.com{u}</loc><lastmod>2024-02-23T00:{i:02d}:00+05:30</lastmod>'
               f'<image:image><image:loc>https://media.andhrajyothy.com/x{i}.jpg</image:loc><image:title>క్యాప్షన్ {i}</image:title></image:image></url>')
xml.append("</urlset>")
kind, rows = A.parse_sitemap("".join(xml).encode())
assert kind == "urlset" and len(rows) == len(URLS) and rows[0]["image_caption"] == "క్యాప్షన్ 0"

mrows = list(csv.DictReader(open(os.path.join(os.path.dirname(__file__), "data", "mandals_ap_tg.csv"), encoding="utf-8")))
MI = A.build_mandal_index(mrows)
recs = [A.classify(r["loc"], MI) for r in rows]
for r in recs:
    print(r["id"], r["section"], r["sub"], r["media"], r["scope"], r["state"], r["district_old"],
          r["district_new_hint"], r["mandal_hint"], r["desk_tag"])
R = {r["id"]: r for r in recs}
assert R[1215349]["state"] == "AP" and R[1215349]["district_old"] == "Anantapur" and R[1215349]["desk_tag"] is None
assert R[1215330]["district_old"] is None and R[1215330]["scope"] == "andhra"
assert R[1215460]["district_old"] == "Hyderabad" and R[1215460]["desk_tag"] == "anr"
assert R[1215567]["district_new_hint"] == "Kumuram Bheem Asifabad"
assert R[1215467]["media"] == "video" and R[1215467]["sub"] == "abn-videos"
assert R[1215512]["desk_tag"] == "pcs-spl"
assert R[1215452]["scope"] == "politics" and R[1215452]["sub"] == "lok-sabha"
assert "Dharmavaram" in (R[1215313]["mandal_hint"] or ""), R[1215313]["mandal_hint"]
assert "Huzurnagar" in (R[1215311]["mandal_hint"] or ""), R[1215311]["mandal_hint"]
rep = A.structure_report(recs)
for k, v in rep.items():
    print(k, dict(v.most_common()))
assert A.youtube_id("https://www.youtube.com/embed/dQw4w9WgXcQ?x") == "dQw4w9WgXcQ"
k2, idx = A.parse_sitemap(b'<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><sitemap><loc>a</loc></sitemap></sitemapindex>')
assert k2 == "index" and idx[0]["loc"] == "a"
people = list(csv.DictReader(open(os.path.join(os.path.dirname(__file__), "data", "people_ap_tg.tsv"), encoding="utf-8"), delimiter="\t"))
LI = A.build_leader_index(people, [m["mandal"] for m in mrows] + [m["district"] for m in mrows] + [p["latest_constituency"] for p in people])
assert A.find_leaders(LI, ["మంత్రి పొంగులేటికి వినతిపత్రం అందజేస్తున్న నాయకులు"]) == ["Ponguleti Srinivasa Reddy (TG-0572)"]
assert A.find_leaders(LI, ["పొంగులేటి మాట్లాడుతున్న దృశ్యం"]) == ["Ponguleti Srinivasa Reddy (TG-0572)"]
assert A.find_leaders(LI, ["కేసీఆర్‌ను కలిసిన నేతలు"]) == ["K. Chandrashekar Rao (TG-0382)"]
assert A.find_leaders(LI, ["విరిగిపడిన వేపచెట్టు కొమ్మ"]) == []
assert A.find_leaders(LI, [], A.slug_tokens("cm-revanth-reddy-pays-tribute-to-lasya-nandita")) == ["Anumula Revanth Reddy (TG-0491)", "G. Lasya Nanditha (TG-0489)"]
assert A.find_leaders(LI, [], A.slug_tokens("the-farmer-lied")) == []
print("ok")
