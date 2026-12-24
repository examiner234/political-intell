import photo_core as P
html = '''<div class="row">
<div class="card"><div><span>BRS</span><a href="/mlatrack/kalvakuntla-chandrashekar-rao-1"><img src="/files/mlatrack/telangana/3/mla_images/Kalvakuntla Chandrashekar Rao.jpg"></a>
<h3><a href="/mlatrack/kalvakuntla-chandrashekar-rao-1">Kalvakuntla Chandrashekar Rao</a></h3><div>Gajwel</div><div>Telangana</div></div><div>69 yrs</div></div>
<div class="card"><div><span>INC</span><a href="/mlatrack/x"><img src="<https://prsindia.org/files/mlatrack/telangana/3/mla_images/Bhoopathi Reddy Rekulapally.jpg>"></a>
<h3><a href="/mlatrack/x">Bhoopathi Reddy Rekulapally</a></h3><div>Nizamabad (Rural)</div><div>Telangana</div></div></div>
<div class="card"><div><img src="/files/mlatrack/telangana/3/mla_images/Someone Else.jpg"><h3>Someone Else</h3><div>Nowhere</div><div>Telangana</div></div></div>
<img src="/logo.png"></div>'''
cards = P.parse_cards(html)
assert len(cards) == 3 and cards[0]["name"] == "Kalvakuntla Chandrashekar Rao" and cards[0]["photo"].startswith("https://prsindia.org/files/mlatrack/telangana/3/mla_images/Kal"), cards[0]
assert cards[1]["photo"].startswith("https://prsindia.org/files") and "Gajwel" in cards[0]["texts"]
contests = [
 {"person_id": "TG-0382", "name": "K. Chandrashekar Rao", "state": "Telangana", "constituency": "Gajwel", "election": "Assembly 2023", "result": "Won"},
 {"person_id": "TG-0382", "name": "K. Chandrashekar Rao", "state": "Telangana", "constituency": "Kamareddy", "election": "Assembly 2023", "result": "Runner-up"},
 {"person_id": "TG-0100", "name": "R. Bhupathi Reddy", "state": "Telangana", "constituency": "Nizamabad Rural", "election": "Assembly 2023", "result": "Won"},
 {"person_id": "TG-0200", "name": "Other Person", "state": "Telangana", "constituency": "Siddipet", "election": "Assembly 2023", "result": "Won"},
]
m = P.match(cards, contests, "Telangana", "Assembly 2023")
assert [(x[1], x[2]) for x in m] == [("TG-0382", "seat+name"), ("TG-0100", "seat+name")], m
people = [{"person_id": "TG-0382", "name": "K. Chandrashekar Rao"}, {"person_id": "TG-0383", "name": "Kalvakuntla Taraka Rama Rao"},
          {"person_id": "AP-1", "name": "Nara Chandrababu Naidu"}]
assert P.find_leader("KCR", people)["person_id"] == "TG-0382"
assert P.find_leader("KTR", people)["person_id"] == "TG-0383"
assert P.find_leader("Chandrababu Naidu", people)["person_id"] == "AP-1"
assert P.find_leader("Nobody Here", people) is None
assert P.name_score("Bhoopathi Reddy Rekulapally", "R. Bhupathi Reddy") == 1.0
print("all tests pass")
