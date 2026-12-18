# Boundaries and search grid: Andhra Pradesh and Telangana (built 18 Dec 2026)

## Files
- `clean/mandals_ap_tg.geojson`: 1,258 mandals (AP 671 in 26 districts, TG 587 in 33 districts). Used for the grid.
- `clean/assembly_ap_tg.geojson`: 294 assembly seats (175 AP, 119 TG), 2008 delimitation.
- `clean/lok_sabha_ap_tg.geojson`: 42 Lok Sabha seats (25 AP, 17 TG).
- `cells_500m.parquet` / `cells_500m.csv.gz`: 1,107,248 search cells (AP 654,146, TG 453,102).
- `grid_meta.json`: grid origin and step, plus counts of bigger blocks on the same grid.
- `raw/`: the AP and TG parts of each source file, unchanged.

## Grid
Cells are 0.004522 deg latitude x 0.004684 deg longitude, which is 0.50 km north-south and 0.49 to 0.51 km east-west across both states (about 0.25 sq km each). Origin 12.5 N, 76.5 E. Cell id is `row_col`.
A cell is kept if it touches any mandal. Each cell is tagged by its centre point: state, district, mandal (LGD code), assembly seat and Lok Sabha seat (nearest polygon where the centre falls in the sea or on a border).
Same grid in bigger blocks: 1 km 278,516; 2 km 70,409; 4 km 17,938.

## Sources compared
| Source | What | Version | Licence | Used? |
|---|---|---|---|---|
| ramSeraph/indian_admin_boundaries, release `subdistricts`, LGD_Subdistricts | Mandals with LGD codes, from LGD/Bharatmaps | File dated Nov 2023; has AP's 26 new districts (2022) | CC0, credit datameet and the government source | **Yes, for mandals** |
| same, SOI_Subdistricts | Survey of India tehsils | Dec 2023 file but AP still in 13 old districts, TG 441 mandals | CC0 (same note) | Kept in raw only |
| same, release `constituencies`, LGD_Assembly / LGD_Parliament | ECI seats via Bharatmaps | 2008 delimitation, Dec 2023 file | CC0 (same note) | **Yes, for seats** |
| datameet/maps `assembly-constituencies/India_AC` | Seats scraped from ECI polling station site | 2008 delimitation; TG seats still labelled Andhra Pradesh; README notes a slight shift | CC BY 2.5 India | Raw only, as a cross-check |
| datameet/maps `parliamentary-constituencies/india_pc_2019` | Lok Sabha seats | 2019 | CC BY-SA 2.5 India | Raw only, as a cross-check |
| Open Data Telangana on AIKosh: district and mandal shapefiles | 632 TG mandals, 33 districts | Uploaded Feb 2025 | Open Government Licence India | Not downloaded: needs a request form |
| AP State SDI portal (APSAC GeoNetwork), "Administrative Boundaries" | AP state, district, mandal, village layers | Metadata dated Oct 2021 | "Copyright", other restrictions | Not downloaded: no open download link given |
| ISRO Bhuvan | Admin boundaries shown as map layers (WMS) | n/a | n/a | Not downloaded: Bhuvan's FAQ says thematic maps can't be downloaded as shapefiles; its hosts are also blocked from this session |
| LGD / Bharatmaps map service (mapservice.gov.in) | The original of the LGD files above | live | government | Blocked from this session; the ramSeraph copy is the same data |

## Known gaps
- Telangana: LGD file has 587 mandals; Open Data Telangana lists 632, so about 45 mandals created recently are inside their parent mandal here. Coverage is complete, only the mandal name is the older one for those areas.
- Assembly file uses the 2008 seat numbers for undivided AP (TG 1 to 119, AP 120 to 294); `ac_no_2008` keeps that number.
- Bhadrachalam (2008 seat 119) is one polygon that still includes the 7 mandals moved to AP in 2014 (Chintur, Kunavaram, Vararamachandrapuram, part of Bhadrachalam rural). Cells there get AP from the mandal layer but "Bhadrachalam (ST)" as the seat. Check that area by hand if seat tags matter.
- Dropped from the LGD assembly file: 2 unnamed slivers (about 10 and 20 sq km) and Yanam (Puducherry).
