"""Builds section4/departments.csv and .xlsx: secretariat departments of AP and Telangana,
with website and Section 4(1)(b) disclosure links. Edit the rows here and rerun."""
import csv, pathlib
import pandas as pd

_HERE = pathlib.Path(__file__).resolve().parent
OUT = _HERE.parent if _HERE.name == "build" else _HERE
AP_SRC = "AP Finance Dept HOD list (apfinance.gov.in/hod-list.html)"
TG_SRC = "telangana.gov.in departments page (?p=3264) + ?p=2282 + cabinet portfolios"

# state, department, main wings / heads of department, website, section4_url, section4_scope, notes, list_source
AP = [
 ("Agriculture, Marketing and Co-operation", "Agriculture; Horticulture; Sericulture; Agricultural Marketing; Registrar of Co-operative Societies", "https://www.apagrisnet.gov.in", "", "", ""),
 ("Animal Husbandry, Dairy Development and Fisheries", "Animal Husbandry; Fisheries", "https://fisheries.ap.gov.in", "", "", "AH site: ahd.aptonline.in"),
 ("Backward Classes Welfare", "BC Welfare", "", "", "", ""),
 ("Environment, Forest, Science and Technology", "Principal Chief Conservator of Forests", "https://forests.ap.gov.in", "", "", ""),
 ("Higher Education", "Collegiate Education; State Archives; Oriental Manuscripts", "https://apsche.ap.gov.in", "", "", ""),
 ("Energy", "Electrical Safety; Electrical Generation", "", "", "", ""),
 ("School Education", "School Education; Govt Examinations; Adult Education; Public Libraries; Intermediate Education; Textbook Press", "", "", "", "Named 'Secondary Education' on the HOD list"),
 ("Consumer Affairs, Food and Civil Supplies", "Civil Supplies; Legal Metrology; State Consumer Commission", "https://civilsupplies.ap.gov.in", "", "", ""),
 ("Finance", "Treasuries and Accounts; State Audit; Life Insurance; Pay and Accounts; Works Accounts; Revenue Intelligence", "https://apfinance.gov.in", "https://apfinance.gov.in/uploads/RTI-41-b-of-Finance-Dept-2020.pdf", "Department", "Found 2020 edition"),
 ("General Administration", "I&PR; APPSC; ACB; Vigilance and Enforcement; Lokayukta; Vigilance Commission; Chief Electoral Officer; Information Commission and others", "https://www.gad.ap.gov.in", "https://lokayukta.ap.gov.in/files/RTI.pdf", "Head of department only (Lokayukta)", "I&PR site: ipr.ap.gov.in"),
 ("Health, Medical and Family Welfare", "Medical Education; Public Health; Family Welfare; IPM; AYUSH; Drugs Control; Secondary Health", "https://hmfw.ap.gov.in", "", "", ""),
 ("Home", "Police (DGP); Prisons; Fire Services; Sainik Welfare; Printing and Stationery; Prosecutions; CID; APSP; EAGLE and others", "", "", "", ""),
 ("Housing", "Weaker Section Housing", "", "", "", ""),
 ("Water Resources", "CADA; Ground Water; Irrigation projects and circles; Polavaram; R&R; Quality Control and others", "", "", "", ""),
 ("Infrastructure and Investment", "State Ports Directorate", "", "", "", ""),
 ("Industries and Commerce", "Industries; Handlooms and Textiles; Mines and Geology; Sugarcane Commissioner", "https://www.apindustries.gov.in", "", "", "Mines: mines.ap.gov.in; Handlooms: aphandtex.gov.in"),
 ("Information Technology, Electronics and Communications", "Electronically Deliverable Services", "https://apit.ap.gov.in", "", "", ""),
 ("Labour, Factories, Boilers and Insurance Medical Services", "Labour; Factories; Boilers; Insurance Medical Services; Labour Courts", "https://factories.ap.gov.in", "", "", ""),
 ("Law", "High Court Registrar General; Advocate General; Legal Services Authority; Judicial Academy", "", "", "", ""),
 ("Legislature", "Legislature Secretariat", "", "", "", "Not a government department in the usual sense; kept because the finance list carries it"),
 ("Municipal Administration and Urban Development", "Municipal Administration (CDMA); Town and Country Planning; Public Health Engineering; APCRDA", "", "https://cdmaold.cdma.ap.gov.in/sites/default/files/RTI_Act_4(1)b_21_10_2024.pdf", "Head of department only (CDMA)", "APCRDA also posts one: crda.ap.gov.in RTI 4(1)(b), Sept 2025"),
 ("Minorities Welfare", "Minorities Commission; Minorities Welfare", "", "", "", ""),
 ("Public Enterprises", "", "", "", "", ""),
 ("Planning", "Economics and Statistics", "https://www.apsdps.ap.gov.in", "", "", ""),
 ("Panchayat Raj and Rural Development", "Panchayat Raj; PR Engineering; State Election Commission; Rural Development; Rural Water Supply; APSIRD", "", "", "", ""),
 ("Revenue", "Land Administration (CCLA); Commercial Taxes; Excise; Survey and Land Records; Endowments; Registration and Stamps; Disaster Management", "", "", "", "Excise: apcpe.aptonline.in"),
 ("Skills Development and Training", "Employment and Training; Technical Education", "https://employment.ap.gov.in", "", "", ""),
 ("Social Welfare", "Social Welfare; SW Residential Schools Society", "", "", "", ""),
 ("Tribal Welfare", "Tribal Welfare; TW Engineering; TW Residential Schools Society", "", "https://www.aptwgurukulam.ap.gov.in/pdf/rti/Section 4(1)(b)(xiv).pdf", "Head of department only (TW Gurukulam society)", "Posted section by section"),
 ("Transport, Roads and Buildings", "R&B wings; Transport; Public Transport (APSRTC); National Highways", "", "", "", ""),
 ("Women, Children, Differently Abled and Senior Citizens", "WD&CW; Differently Abled, Transgender and Senior Citizens; Juvenile Welfare", "", "", "", ""),
 ("Youth Advancement, Tourism and Culture", "Cultural Affairs; Tourism; Youth Services; NCC; SAAP; Archaeology and Museums", "", "https://www.youthservices.ap.gov.in/theme/RTI/RTI-YouthServices.pdf", "Head of department only (Youth Services)", ""),
 ("Gram and Ward Sachivalayam (Village and Ward Secretariats)", "Village and Ward Secretariats", "", "", "", "On the finance HOD list as GWS"),
 ("Economically Weaker Sections Welfare", "", "", "", "", "On the finance HOD list"),
 ("Real Time Governance", "RTGS", "", "", "", "On the finance HOD list"),
]

TG = [
 ("Agriculture and Co-operation", "Agriculture; Horticulture; Agricultural Marketing; Co-operation", "", "", "", "Co-operation: cooperation.telangana.gov.in; Horticulture: horticulture.tg.nic.in"),
 ("Animal Husbandry, Dairy Development and Fisheries", "Animal Husbandry; Dairy; Fisheries", "", "", "", ""),
 ("Backward Classes Welfare", "BC Welfare", "", "", "", ""),
 ("Consumer Affairs, Food and Civil Supplies", "Civil Supplies; Legal Metrology", "https://www.civilsupplies.telangana.gov.in", "", "", ""),
 ("Endowments", "Endowments", "https://endowments.ts.nic.in", "", "", "Issues orders as Revenue (Endowments)"),
 ("Energy", "Electrical Inspectorate", "", "", "", "Electrical Inspectorate: tgceig.cgg.gov.in"),
 ("Environment, Forests, Science and Technology", "Forests (PCCF)", "https://forests.telangana.gov.in", "", "", ""),
 ("Finance", "Treasuries; State Audit; Pay and Accounts; Insurance", "https://finance.telangana.gov.in", "", "", ""),
 ("General Administration", "Vigilance Commission; Lokayukta; Information Commission; TGPSC and others", "https://tggad.cgg.gov.in", "https://www.tvc.telangana.gov.in/pdfs/RTI4-1b-information.pdf", "Head of department only (Vigilance Commission)", "Lokayukta and Information Commission also post 4(1)(b)"),
 ("Health, Medical and Family Welfare", "Public Health; Medical Education; AYUSH; Drugs Control and others", "https://health.telangana.gov.in", "", "", ""),
 ("Higher Education", "Collegiate Education; Technical Education; TGCHE", "", "", "", "Listed separately from School Education on the state portal"),
 ("Home", "Police; Prisons; Fire Services; Sainik Welfare and others", "", "", "", "Sainik Welfare: sainik.telangana.gov.in"),
 ("Housing", "Housing Corporation", "", "", "", ""),
 ("Industries and Commerce", "Industries; Mines and Geology; Handlooms and Textiles", "https://industries.telangana.gov.in", "https://ipass.telangana.gov.in/Industries/Library/RTI Act 2005 Sec 4(1) b(1)-Final-25.09.2025.pdf", "Head of department (Commissioner of Industries)", "Mines: mines.telangana.gov.in"),
 ("Information and Public Relations", "I&PR Commissionerate", "", "", "", "Runs the state RTI portal (rti.telangana.gov.in)"),
 ("Information Technology, Electronics and Communications", "ESD; e-governance", "https://it.telangana.gov.in", "", "", ""),
 ("Irrigation and Command Area Development", "Irrigation projects; Ground Water; CAD", "https://irrigation.telangana.gov.in/icad/home", "", "", "Ground Water: gwrms.telangana.gov.in"),
 ("Labour, Employment, Training and Factories", "Labour; Factories; Employment and Training; Insurance Medical Services", "https://labour.telangana.gov.in", "", "", "Factories: tgfactories.cgg.gov.in"),
 ("Law", "Advocate General; Legal Services; Legislative Affairs", "https://law.telangana.gov.in", "", "", ""),
 ("Legislature", "Legislature Secretariat", "", "", "", "Not a government department in the usual sense"),
 ("Minorities Welfare", "Minorities Welfare; Wakf; Minorities Commission", "", "", "", ""),
 ("Municipal Administration and Urban Development", "CDMA; Town and Country Planning; Public Health Engineering; GHMC; HMDA", "", "https://cdma.cgg.gov.in/cdma/Files/RTI%20Act/RTI-41b-2018-English-Version.pdf", "Head of department only (CDMA)", "2018 edition"),
 ("Panchayat Raj and Rural Development", "Panchayat Raj; PR Engineering; Rural Development; Rural Water Supply (Mission Bhagiratha)", "", "", "", ""),
 ("Planning", "Economics and Statistics", "", "", "", ""),
 ("Public Enterprises", "", "", "", "", ""),
 ("Revenue", "Land Administration (CCLA); Registration and Stamps; Commercial Taxes; Prohibition and Excise; Disaster Management", "", "https://excise.telangana.gov.in/RDLCReports/NewDocs/RTI ACT 4 (1) (b)_27.02.2025.pdf", "Head of department only (Excise)", "Commercial Taxes: tgct.gov.in"),
 ("School Education", "School Education; Intermediate Education; Govt Examinations; Libraries", "", "", "", ""),
 ("Scheduled Castes Development (Social Welfare)", "SC Development; SW Residential Schools Society", "", "", "", "Portal lists it as Social Welfare"),
 ("Transport, Roads and Buildings", "R&B; Transport; TGSRTC", "", "", "", ""),
 ("Tribal Welfare", "Tribal Welfare; TW Engineering; TW Residential Schools Society", "", "", "", ""),
 ("Women Development and Child Welfare", "WD&CW; Juvenile Welfare", "", "", "", ""),
 ("Empowerment of Persons with Disabilities, Senior Citizens and Transgender Persons", "Disabled Welfare", "https://wdsc.telangana.gov.in", "", "", "Separate department since the portal list"),
 ("Youth Advancement, Tourism and Culture", "Youth Services; Sports; Tourism; Culture; Archaeology", "", "", "", ""),
]


# Extra sites to search (heads of department etc.), by (state, department)
SITES = {
 ("Andhra Pradesh","Agriculture, Marketing and Co-operation"): ["https://vyavasayamarketingshakha.ap.gov.in","https://cooperation.ap.gov.in","https://horticulture.ap.nic.in","https://apseeds.ap.gov.in"],
 ("Andhra Pradesh","Animal Husbandry, Dairy Development and Fisheries"): ["https://ahd.aptonline.in"],
 ("Andhra Pradesh","Higher Education"): [],
 ("Andhra Pradesh","School Education"): ["https://cse.ap.gov.in","https://bse.ap.gov.in"],
 ("Andhra Pradesh","Consumer Affairs, Food and Civil Supplies"): ["https://aplm.gov.in"],
 ("Andhra Pradesh","Finance"): ["https://apcfss.in","https://stateaudit.ap.gov.in"],
 ("Andhra Pradesh","General Administration"): ["https://ipr.ap.gov.in","https://lokayukta.ap.gov.in"],
 ("Andhra Pradesh","Health, Medical and Family Welfare"): ["https://ayush.ap.gov.in","https://dme.ap.nic.in"],
 ("Andhra Pradesh","Industries and Commerce"): ["https://www.mines.ap.gov.in","https://www.aphandtex.gov.in","https://handlooms.ap.gov.in"],
 ("Andhra Pradesh","Municipal Administration and Urban Development"): ["https://cdma.ap.gov.in","https://cdmaold.cdma.ap.gov.in","https://crda.ap.gov.in"],
 ("Andhra Pradesh","Revenue"): ["https://apcpe.aptonline.in"],
 ("Andhra Pradesh","Social Welfare"): ["https://apswreis.apcfss.in"],
 ("Andhra Pradesh","Tribal Welfare"): ["https://www.aptwgurukulam.ap.gov.in"],
 ("Andhra Pradesh","Youth Advancement, Tourism and Culture"): ["https://www.youthservices.ap.gov.in"],
 ("Telangana","Agriculture and Co-operation"): ["https://cooperation.telangana.gov.in","https://horticulture.tg.nic.in"],
 ("Telangana","Animal Husbandry, Dairy Development and Fisheries"): ["https://ahddf.telangana.gov.in"],
 ("Telangana","Backward Classes Welfare"): ["https://tgbcwd.cgg.gov.in"],
 ("Telangana","Energy"): ["https://tgceig.cgg.gov.in","https://tgsouthernpower.org"],
 ("Telangana","General Administration"): ["https://www.tvc.telangana.gov.in","https://lokayukta.telangana.gov.in","https://tgic.telangana.gov.in"],
 ("Telangana","Health, Medical and Family Welfare"): ["https://ayush.telangana.gov.in"],
 ("Telangana","Higher Education"): ["https://tgche.ac.in"],
 ("Telangana","Home"): ["https://sainik.telangana.gov.in"],
 ("Telangana","Industries and Commerce"): ["https://ipass.telangana.gov.in","https://mines.telangana.gov.in"],
 ("Telangana","Information and Public Relations"): ["https://rti.telangana.gov.in"],
 ("Telangana","Irrigation and Command Area Development"): ["https://gwrms.telangana.gov.in"],
 ("Telangana","Labour, Employment, Training and Factories"): ["https://tgfactories.cgg.gov.in"],
 ("Telangana","Law"): ["https://tslsa.telangana.gov.in"],
 ("Telangana","Municipal Administration and Urban Development"): ["https://cdma.cgg.gov.in"],
 ("Telangana","Panchayat Raj and Rural Development"): ["https://tgird.telangana.gov.in"],
 ("Telangana","Revenue"): ["https://excise.telangana.gov.in","https://www.tgct.gov.in"],
 ("Telangana","Scheduled Castes Development (Social Welfare)"): ["https://tgswreis.telangana.gov.in","https://telanganaepass.cgg.gov.in"],
 ("Telangana","Youth Advancement, Tourism and Culture"): ["https://tgtdc.in"],
}

# Section 4(1)(b) documents found by web search on 2026-12-19: (state, department, issuing office, url, edition)
DOCS = [
 ("Andhra Pradesh","Finance","Finance Department (secretariat)","https://apfinance.gov.in/uploads/RTI-41-b-of-Finance-Dept-2020.pdf","2020"),
 ("Andhra Pradesh","Finance","AP Centre for Financial Systems and Services","https://apcfss.in/downloads/RTIACTManualforAPCFSS.pdf",""),
 ("Andhra Pradesh","General Administration","Lokayukta","https://lokayukta.ap.gov.in/files/RTI.pdf",""),
 ("Andhra Pradesh","Municipal Administration and Urban Development","Commissioner and Director of Municipal Administration","https://cdmaold.cdma.ap.gov.in/sites/default/files/RTI_Act_4(1)b_21_10_2024.pdf","2024-10-21"),
 ("Andhra Pradesh","Municipal Administration and Urban Development","APCRDA (English)","https://crda.ap.gov.in/apcrdacommuni/media/APCRDADOCS/RTI/RTI 4(1)(b)-- English.pdf",""),
 ("Andhra Pradesh","Municipal Administration and Urban Development","APCRDA (Telugu)","https://crda.ap.gov.in/apcrdacommuni/media/APCRDADOCS/RTI/RTI 4(1)(b) Telugu Final of September 2025.pdf","2025-09"),
 ("Andhra Pradesh","Tribal Welfare","TW Residential Educational Institutions Society, item xiv","https://www.aptwgurukulam.ap.gov.in/pdf/rti/Section 4(1)(b)(xiv).pdf",""),
 ("Andhra Pradesh","Tribal Welfare","TW Residential Educational Institutions Society, item xv","https://www.aptwgurukulam.ap.gov.in/pdf/rti/Section 4(1)(b)(xv).pdf",""),
 ("Andhra Pradesh","Youth Advancement, Tourism and Culture","Youth Services","https://www.youthservices.ap.gov.in/theme/RTI/RTI-YouthServices.pdf",""),
 ("Andhra Pradesh","Youth Advancement, Tourism and Culture","APSTEP","https://www.youthservices.ap.gov.in/theme/RTI/RTI-APSTEP.pdf",""),
 ("Andhra Pradesh","School Education","Commissioner of School Education","https://cse.ap.gov.in/DSE/pdf/RTI_ACT_UPDATAED.pdf",""),
 ("Andhra Pradesh","School Education","Board of Secondary Education","https://bse.ap.gov.in/Downloads/RTI_Act_DepartmentalManual_2026.pdf","2026"),
 ("Andhra Pradesh","Social Welfare","SW Residential Educational Institutions Society","https://apswreis.apcfss.in/pdf/APSWREIS_4_(1)_b (1).pdf",""),
 ("Andhra Pradesh","Health, Medical and Family Welfare","Director of Medical Education","https://dme.ap.nic.in/leftmenu_pages/rti/41b.pdf",""),
 ("Andhra Pradesh","Agriculture, Marketing and Co-operation","Agriculture Department (English)","https://apagrisnet.gov.in/pdf/41bEng.pdf",""),
 ("Andhra Pradesh","Agriculture, Marketing and Co-operation","Agriculture Department","https://apagrisnet.gov.in/pdf/RTI41B.pdf",""),
 ("Andhra Pradesh","Agriculture, Marketing and Co-operation","Agriculture, C&DA wing","https://apagrisnet.gov.in/pdf/4(1)b of C&DA(English).pdf",""),
 ("Andhra Pradesh","Agriculture, Marketing and Co-operation","AP Seeds Development Corporation","https://apseeds.ap.gov.in/PDF/RTI/RTI_2025.pdf","2025"),
 ("Andhra Pradesh","Agriculture, Marketing and Co-operation","AP Seeds Development Corporation","https://apseeds.ap.gov.in/PDF/RTI/RTI, 2020.pdf","2020"),
 ("Andhra Pradesh","Industries and Commerce","Handlooms and Textiles","https://handlooms.ap.gov.in/documents/RTI_Handbook.pdf",""),
 ("Telangana","Municipal Administration and Urban Development","Commissioner and Director of Municipal Administration","https://cdma.cgg.gov.in/cdma/Files/RTI%20Act/RTI-41b-2018-English-Version.pdf","2018"),
 ("Telangana","General Administration","Vigilance Commission","https://www.tvc.telangana.gov.in/pdfs/RTI4-1b-information.pdf",""),
 ("Telangana","General Administration","Lokayukta","https://lokayukta.telangana.gov.in/files/RTI.pdf",""),
 ("Telangana","General Administration","Information Commission","https://tgic.telangana.gov.in/TSIC41b/TSIC/TSIC_41b_30.pdf",""),
 ("Telangana","Revenue","Prohibition and Excise","https://excise.telangana.gov.in/RDLCReports/NewDocs/RTI ACT 4 (1) (b)_27.02.2025.pdf","2025-02-27"),
 ("Telangana","Industries and Commerce","Commissioner of Industries","https://ipass.telangana.gov.in/Industries/Library/RTI Act 2005 Sec 4(1) b(1)-Final-25.09.2025.pdf","2025-09-25"),
 ("Telangana","Panchayat Raj and Rural Development","Institute of Rural Development (TGIRD)","https://tgird.telangana.gov.in/documents/rti/RTI-ACt 4(1)(b) of TSIRD.pdf",""),
 ("Telangana","Scheduled Castes Development (Social Welfare)","SC Development Department","https://telanganaepass.cgg.gov.in/downloads/SCDD-RTIManual.pdf",""),
 ("Telangana","Scheduled Castes Development (Social Welfare)","SW Residential Educational Institutions Society","https://tgswreis.telangana.gov.in/RTI-2020.pdf","2020"),
 ("Telangana","Higher Education","Council of Higher Education (RTI guide)","https://tgche.ac.in/storage/2024/12/rti_guide.pdf","2024-12"),
 ("Telangana","Law","State Legal Services Authority","https://tslsa.telangana.gov.in/rti4-1-b.pdf",""),
 ("Telangana","Energy","TG Southern Power Distribution Company","https://tgsouthernpower.org/resources/PDF/downloads/RTI Act MANUAL 5(1) & 5(2).pdf",""),
 ("Telangana","Youth Advancement, Tourism and Culture","TG Tourism Development Corporation","https://tgtdc.in/assets/img/pdf/RTI1.pdf",""),
]

rows = []
for state, data, src in (("Andhra Pradesh", AP, AP_SRC), ("Telangana", TG, TG_SRC)):
    for i, (d, w, site, _s4, _scope, notes) in enumerate(data, 1):
        docs = [x for x in DOCS if x[0] == state and x[1] == d]
        sites = [site] if site else []
        sites += [u for u in SITES.get((state, d), []) if u not in sites]
        rows.append({"state": state, "no": i, "department": d, "wings_and_heads_of_department": w,
                     "website": site, "other_sites": "; ".join(sites[1:] if site else sites),
                     "section4_docs_found": len(docs),
                     "section4_found_for": "; ".join(x[2] for x in docs),
                     "section4_urls": "\n".join(x[3] for x in docs),
                     "notes": notes, "list_source": src})
df = pd.DataFrame(rows)
df.to_csv(OUT / "departments.csv", index=False)
with pd.ExcelWriter(OUT / "departments.xlsx", engine="openpyxl") as xw:
    for st in ("Andhra Pradesh", "Telangana"):
        df[df.state == st].to_excel(xw, sheet_name=st, index=False)
docs = pd.DataFrame(DOCS, columns=["state", "department", "issued_by", "url", "edition"])
docs.to_csv(OUT / "section4_docs_found.csv", index=False)
with pd.ExcelWriter(OUT / "departments.xlsx", engine="openpyxl", mode="a") as xw:
    docs.to_excel(xw, sheet_name="Disclosures found", index=False)
print(df.groupby("state").agg(n=("department", "size"), with_docs=("section4_docs_found", lambda s: (s > 0).sum()), docs=("section4_docs_found", "sum")))
