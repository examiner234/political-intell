import json
BR = 'claude/project-thread-sk7my8'
RAW = f'https://raw.githubusercontent.com/examiner234/political-intell/{BR}/churches/thread'
cells = []
def md(s): cells.append({'cell_type': 'markdown', 'metadata': {}, 'source': s.strip('\n')})
def code(s): cells.append({'cell_type': 'code', 'metadata': {}, 'execution_count': None, 'outputs': [], 'source': s.strip('\n')})
md('''# Churches per assembly seat: numbers, maps and a thread draft

Reads `churches_ap_tg.csv` and `churches_tg.csv` from your Drive and, for Andhra Pradesh and Telangana:

1. keeps only churches not marked closed on Google Maps, one per place ID;
2. counts churches per assembly seat and per district, and churches per 1,000 people (Census 2011);
3. saves `church_counts.xlsx` (States, Districts, Seats, Method) and `church_counts_by_seat.csv`;
4. draws six pictures for X (a seat map, highest and lowest 10 seats, and all districts, for each state);
5. fills in the thread draft and saves `thread_filled.txt`;
6. **by Lok Sabha seat**: one picture for the whole state, then one picture per Lok Sabha seat with its 7 assembly seats, church numbers and church types (from the church name: Pentecostal / Independent, Pentecostal (original), Catholic and so on), with your X handle at the bottom, in two styles: plain white and colourful (`*_color.png`, dark background, bright colours); and a ready thread per state, `thread_ap.txt` and `thread_tg.txt`.

**City seats.** The seat boundary map is off inside cities, so churches in dense city areas are placed by the nearest ECI polling stations (2017 list, with their seat numbers) instead.\n\nEverything goes to `MyDrive/political-intell/churches/thread`. No Google API calls and no key needed. Run all.

**Seat population.** Census 2011 counts people by mandal, and seats cut through city mandals, so each state's 2011 population is spread over its seats by each seat's share of registered voters (ECI rolls: AP 2024, Telangana 2023). The plain area-weighted figure is in the Seats sheet too. District population is the sum of its mandals.''')
code('''# ---- Settings
OUT_DIR = '/content/drive/MyDrive/political-intell/churches'
FILES   = ['churches_ap_tg.csv', 'churches_tg.csv']   # both are read; a church in both counts once
HANDLE  = 'x.com/ilastindian'   # printed at the bottom of each Lok Sabha picture
SOURCE  = 'Church listings on Google Maps, Dec 2026; population Census 2011.\\nSeats: 2008 delimitation. Not an official count.'
''')
code(f'''# ---- Setup: Drive and the small files this needs (seat shapes, populations, code)
import os, sys, urllib.request, importlib
from google.colab import drive
drive.mount('/content/drive')
RAW = '{RAW}'
os.makedirs('/content/thread', exist_ok=True)
for f in ['thread_core.py', 'thread_template.txt', 'seat_population.csv', 'district_population.csv',
          'mandal_main_seat.csv', 'seats_ap_tg.geojson.gz', 'districts_ap_tg.geojson.gz',
          'classify.py', 'seat_pc.csv', 'pc_ap_tg.geojson.gz', 'polling_stations_2017.csv']:
    urllib.request.urlretrieve(RAW + '/' + f, '/content/thread/' + f)
sys.path.insert(0, '/content/thread')
import pandas as pd, thread_core as tc; importlib.reload(tc)
T, OUT = '/content/thread/', OUT_DIR + '/thread/'
os.makedirs(OUT, exist_ok=True)
missing = [f for f in FILES if not os.path.exists(OUT_DIR + '/' + f)]
assert not missing, f'Not on Drive yet: {{missing}}. Run that notebook first.'
print('ready')''')
code('''# ---- Read and clean
tc.POLLING = (pd.read_csv(T + 'polling_stations_2017.csv'), tc.read_geo(T + 'seats_ap_tg.geojson.gz'))  # fixes city seats
raw = tc.read_churches([OUT_DIR + '/' + f for f in FILES])
d, log = tc.clean(raw, pd.read_csv(T + 'mandal_main_seat.csv'))
print('Google status of each place:', log['status_counts'])
print(f"{log['open_unique']:,} open churches after removing duplicates; {log['in_ap_tg']:,} inside AP and Telangana")
print(f"{log['seat_fixed']:,} moved to the right seat in their own state; {log['no_seat']} with no seat (dropped)")
print(f"{log.get('moved_by_polling_stations', 0):,} city churches moved to their seat by polling-station locations")''')
code('''# ---- Count per state, district and seat, and save the tables
st, dd, s = tc.summarise(d, pd.read_csv(T + 'seat_population.csv'), pd.read_csv(T + 'district_population.csv'))
tc.save_tables(st, dd, s, log, OUT + 'church_counts.xlsx', OUT + 'church_counts_by_seat.csv')
display(st)
for state in tc.STATES:
    print(state, '- seats with the most churches per 1,000 people')
    display(s[s.state == state].head(10)[['ac_no', 'ac_name', 'district', 'churches', 'pop_2011', 'churches_per_1000', 'people_per_church']])''')
code('''# ---- Pictures for X (1080 x 1350)
from IPython.display import Image, display
sg, dg = tc.read_geo(T + 'seats_ap_tg.geojson.gz'), tc.read_geo(T + 'districts_ap_tg.geojson.gz')
pics = []
for state, k in tc.SHORT.items():
    k = k.lower()
    tc.map_png(s, sg, dg, state, OUT + f'{k}_map_seats.png', SOURCE)
    tc.top_bottom_png(s, state, OUT + f'{k}_seats_top_bottom.png', SOURCE)
    tc.districts_png(dd, state, OUT + f'{k}_districts.png', SOURCE)
    pics += [f'{k}_map_seats.png', f'{k}_seats_top_bottom.png', f'{k}_districts.png']
for p in pics: print(p); display(Image(OUT + p, width=420))''')
code('''# ---- Thread draft with the numbers filled in
text, over = tc.fill_thread(open(T + 'thread_template.txt').read(), tc.thread_values(st, dd, s))
open(OUT + 'thread_filled.txt', 'w').write(text)
print(text)
print('Posts over 280 characters:', over or 'none')
print('Saved to', OUT)''')
code('''# ---- By Lok Sabha seat: whole state first, then each Lok Sabha seat with its 7 assembly seats
s, p = tc.pc_summary(s, pd.read_csv(T + 'seat_pc.csv'))
pg = tc.read_geo(T + 'pc_ap_tg.geojson.gz')
p.to_csv(OUT + 'church_counts_by_lok_sabha.csv', index=False)
for state, k in tc.SHORT.items():
    k = k.lower()
    tc.state_png(p, d, pg, state, OUT + f'state_{k}.png', SOURCE, HANDLE)
    tc.state_png_color(p, d, pg, state, OUT + f'state_{k}_color.png', SOURCE, HANDLE)   # colourful version
    tc.dots_png_color(d, sg, pg, state, OUT + f'dots_{k}_color.png', HANDLE)                # every church as a dot
    for n in p[p.state == state].pc_no:
        tc.pc_png(s, p, d, sg, state, n, OUT + f'pc_{k}_{int(n):02d}.png', SOURCE, HANDLE)
        tc.pc_png_color(s, p, d, sg, state, n, OUT + f'pc_{k}_{int(n):02d}_color.png', SOURCE, HANDLE)
    text, over = tc.state_thread(state, s, p, HANDLE)
    open(OUT + f'thread_{k}.txt', 'w').write(text)
    print(state, '- posts over 280 characters:', over or 'none')
display(Image(OUT + 'state_ap_color.png', width=420)); display(Image(OUT + 'pc_ap_01_color.png', width=420))
print(open(OUT + 'thread_ap.txt').read()[:2500])''')
nb = {'nbformat': 4, 'nbformat_minor': 5, 'metadata': {'colab': {'provenance': []}, 'kernelspec': {'name': 'python3', 'display_name': 'Python 3'}}, 'cells': cells}
json.dump(nb, open('churches_thread.ipynb', 'w'), indent=1)
print('cells', len(cells))
