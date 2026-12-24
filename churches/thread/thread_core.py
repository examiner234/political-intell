"""Church counts per assembly seat and district (AP + Telangana), charts and a filled thread draft.
Used by churches_thread.ipynb; also runs locally for tests."""
import gzip, json, re
import numpy as np, pandas as pd, geopandas as gpd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

STATES = ['Andhra Pradesh', 'Telangana']
SHORT = {'Andhra Pradesh': 'AP', 'Telangana': 'TG'}
WANT = ['name', 'place_id', 'lat', 'lng', 'state', 'district', 'mandal', 'ac_no_2008', 'ac_name',
        'business_status', 'g_businessStatus']
OPEN = {'OPERATIONAL'}
CHURCH_TYPES = True   # church type from the name; False for other places
POLLING = None   # set to (polling_stations_df, seat_geo) to fix city seats

# Blue sequential ramp (light to dark) and text inks
RAMP = ['#cce3fd', '#84b9f3', '#338ced', '#1b64be', '#0e3d7e']
BAR = '#2370cd'
INK, INK2, INK3, GRID = '#1a1a1a', '#555555', '#8a8a8a', '#e6e6e6'


def read_churches(paths):
    """Read church files (CSV or Excel). Only lat and lng are required; name, place_id, business_status,
    state, district, mandal and ac_no_2008 are used when present. Only the needed columns are read."""
    frames = []
    for p in paths:
        keep = lambda c: c in WANT or c in ('id', 'latitude', 'longitude', 'lon')
        if p.lower().endswith(('.xlsx', '.xls')): d = pd.read_excel(p, usecols=keep)
        else: d = pd.read_csv(p, usecols=keep, dtype={'place_id': str, 'id': str}, low_memory=False)
        d = d.rename(columns={'latitude': 'lat', 'longitude': 'lng', 'lon': 'lng'})
        if 'place_id' not in d: d['place_id'] = d['id'] if 'id' in d else d.lat.round(5).astype(str) + ',' + d.lng.round(5).astype(str)
        d['source_file'] = p.split('/')[-1]
        frames.append(d)
        print(f'{p.split("/")[-1]}: {len(d):,} rows')
    return pd.concat(frames, ignore_index=True)


def fix_city_seats(d, ps, seat_geo, min_votes=5, dense_km=1.5):
    """The seat boundary map is off inside cities (e.g. Nellore and Kakinada centres fall in the Rural seat,
    Charminar in Goshamahal). ECI polling stations (2017, with their seat number) show where each city seat
    really is. A church moves to another seat only where stations are dense (7th nearest within dense_km),
    at least min_votes of its 7 nearest stations agree, the new seat is in the same state, and neither seat
    is one of the seats missing from the polling-station file (or within 2 km of one)."""
    from scipy.spatial import cKDTree
    f = np.cos(np.radians(17))
    have = set(ps.ac_no_2008)
    sg = seat_geo.to_crs(32644)
    gap = sg[~sg.ac_no_2008.isin(have)].union_all().buffer(2000)
    xy = gpd.GeoSeries(gpd.points_from_xy(d.lng, d.lat), crs=4326).to_crs(32644)
    near_gap = xy.within(gap).values
    t = cKDTree(np.c_[ps.lat, ps.lng * f])
    dist, idx = t.query(np.c_[d.lat, d.lng * f], k=7)
    votes = ps.ac_no_2008.values[idx]
    best = np.array([np.bincount(v).argmax() for v in votes])
    n_best = (votes == best[:, None]).sum(1)
    same_state = (best <= 119) == (d.ac_no_2008.values <= 119)
    move = ((dist[:, -1] * 111 < dense_km) & (n_best >= min_votes) & (best != d.ac_no_2008.values) & same_state
            & d.ac_no_2008.isin(have).values & np.isin(best, list(have)) & ~near_gap)
    d = d.copy(); d.loc[move, 'ac_no_2008'] = best[move]
    return d, int(move.sum())


def fill_tags(d, mandals, seats):
    """Rows with no state, district, mandal or seat get them from their coordinates
    (point in polygon, nearest polygon for points on a border or the coast)."""
    for c in ('state', 'district', 'mandal', 'ac_no_2008'):
        if c not in d: d[c] = np.nan
    d[['state', 'district', 'mandal']] = d[['state', 'district', 'mandal']].astype(object)
    need = d[['state', 'district', 'mandal', 'ac_no_2008']].isna().any(axis=1) & d.lat.notna() & d.lng.notna()
    if not need.any(): return d, 0
    pts = gpd.GeoDataFrame(d.loc[need, ['lat', 'lng']], geometry=gpd.points_from_xy(d.loc[need, 'lng'], d.loc[need, 'lat']), crs=4326).to_crs(32644)
    for layer, cols in ((mandals, ['state', 'district', 'mandal']), (seats, ['ac_no_2008'])):
        L = layer[cols + ['geometry']].to_crs(32644)
        j = gpd.sjoin_nearest(pts[['geometry']], L, how='left', max_distance=5000)
        j = j[~j.index.duplicated()]
        for c in cols: d.loc[need, c] = d.loc[need, c].fillna(j[c])
    return d, int(need.sum())


def clean(d, mandal_seat):
    """Keep churches marked open (or with no status), one row per place ID, seat in the church's own state."""
    log = {'rows_read': len(d)}
    st = pd.Series(np.nan, index=d.index, dtype=object)
    for c in ('business_status', 'g_businessStatus'):
        if c in d: st = st.fillna(d[c].where(d[c].notna() & (d[c].astype(str).str.len() > 0)))
    d['status'] = st
    d['status'] = d.groupby('place_id').status.transform('first')   # same status on every copy of a place
    log['status_counts'] = d.drop_duplicates('place_id').status.fillna('not looked up').value_counts().to_dict()
    d = d[d.status.isna() | d.status.isin(OPEN)]
    d = d.drop_duplicates('place_id')
    log['open_unique'] = len(d)
    d = d[d.state.isin(STATES)].copy()
    log['in_ap_tg'] = len(d)
    # A seat number from the other state (Bhadrachalam still covers the mandals moved to AP in 2014,
    # and a few points sit on the state line) is replaced by the mandal's main seat in its own state.
    seat_state = np.where(d.ac_no_2008 <= 119, 'Telangana', 'Andhra Pradesh')
    fix = (seat_state != d.state.values) | d.ac_no_2008.isna()
    ms = mandal_seat.drop_duplicates(['state', 'mandal']).set_index(['state', 'mandal']).sort_index().main_ac_no_2008
    d.loc[fix, 'ac_no_2008'] = [ms.get((s, m), np.nan) for s, m in zip(d.loc[fix, 'state'], d.loc[fix, 'mandal'])]
    log['seat_fixed'] = int(fix.sum())
    log['no_seat'] = int(d.ac_no_2008.isna().sum())
    d = d.dropna(subset=['ac_no_2008'])
    d['ac_no_2008'] = d.ac_no_2008.astype(int)
    if POLLING is not None:
        d, log['moved_by_polling_stations'] = fix_city_seats(d, *POLLING)
    d['type'] = church_types(d) if CHURCH_TYPES else NO_NAME
    log['types'] = {f'{a} | {b}': int(n) for (a, b), n in d.groupby('state').type.value_counts().items()}
    return d, log


# Church type from its name (classify.py rules). Independent churches are almost all Pentecostal,
# so they are shown together; names that say Pentecostal (IPC, AG, ...) are kept apart as original Pentecostal.
TYPE_OF = {'Pentecostal / charismatic (independent, likely)': 'Pentecostal / Independent',
           'Pentecostal (named)': 'Pentecostal (original)',
           'Catholic': 'Catholic',
           'CSI (Church of South India)': 'CSI, Lutheran, Methodist', 'Lutheran': 'CSI, Lutheran, Methodist',
           'Methodist': 'CSI, Lutheran, Methodist', 'CSI / Anglican-style (St. name)': 'CSI, Lutheran, Methodist',
           'Baptist': 'Baptist',
           'Protestant, type unknown': 'Christian, type not clear'}
TYPES = ['Pentecostal / Independent', 'Pentecostal (original)', 'Catholic', 'CSI, Lutheran, Methodist', 'Baptist',
         'Other named churches', 'Christian, type not clear', 'No clue in name']
NO_NAME = 'Name not looked up'


def church_types(d):
    import classify
    def one(n):
        if not isinstance(n, str) or not n.strip(): return NO_NAME
        den, fam, conf, rule = classify.classify(n)
        if fam == 'Unknown': return 'No clue in name'
        return TYPE_OF.get(den, 'Other named churches')
    return d['name'].map(one) if 'name' in d else pd.Series(NO_NAME, index=d.index)


def type_lines(sub):
    """[(type, count, pct)] in a fixed order, or None when most names were not looked up."""
    c = sub.type.value_counts()
    if c.get(NO_NAME, 0) > len(sub) / 2 or not len(sub): return None
    n = len(sub) - c.get(NO_NAME, 0)
    return [(t, int(c.get(t, 0)), 100 * c.get(t, 0) / n) for t in TYPES]


def _types_block(fig, sub, y, state):
    tl = type_lines(sub)
    if tl is None: return          # no church names (Telangana): leave the block out
    fig.text(0.06, y, 'Church type (from the name)', fontsize=13, weight='bold')
    for i, (t, k, pct) in enumerate(tl):
        x = 0.06 if i < 4 else 0.53
        yy = y - 0.029 * (i % 4 + 1)
        fig.text(x, yy, t, fontsize=11)
        fig.text(x + 0.41, yy, f'{k:,}', fontsize=15, weight='bold', color=RED, ha='right')


def rates(df, n, pop):
    df['churches_per_1000'] = (df[n] / df[pop] * 1000).round(3)
    df['people_per_church'] = (df[pop] / df[n].replace(0, np.nan)).round(0)
    return df


def summarise(d, seats, districts):
    c = d.groupby('ac_no_2008').size().rename('churches')
    s = seats.merge(c, left_on='ac_no_2008', right_index=True, how='left').fillna({'churches': 0})
    s['ac_name'] = [n + ')' if n.count('(') > n.count(')') else n for n in s.ac_name]
    s['churches'] = s.churches.astype(int)
    s = rates(s, 'churches', 'pop_2011')
    s['churches_per_1000_voters'] = (s.churches / s.electors * 1000).round(3)
    s['rank_in_state'] = s.groupby('state').churches_per_1000.rank(ascending=False, method='min').astype(int)
    cd = d.groupby(['state', 'district']).size().rename('churches')
    dd = districts.merge(cd, left_on=['state', 'district'], right_index=True, how='left').fillna({'churches': 0})
    dd['churches'] = dd.churches.astype(int)
    dd = rates(dd, 'churches', 'pop_2011')
    dd['rank_in_state'] = dd.groupby('state').churches_per_1000.rank(ascending=False, method='min').astype(int)
    st = dd.groupby('state').agg(churches=('churches', 'sum'), pop_2011=('pop_2011', 'sum'),
                                 districts=('district', 'size')).reset_index()
    st['seats'] = st.state.map(s.groupby('state').size())
    st = rates(st, 'churches', 'pop_2011')
    return st, dd.sort_values(['state', 'rank_in_state']), s.sort_values(['state', 'rank_in_state'])


METHOD = [
    ('What', 'Churches listed on Google Maps in Andhra Pradesh and Telangana, counted per assembly seat and per district.'),
    ('Church data', 'Google Places Text Search for type "church" over the whole of both states (squares from 5 km down to 0.25 km), then Place Details. Listings, not an official count: unlisted churches are missing and some listings may be wrong.'),
    ('Open only', 'Places Google marks as closed (temporarily or permanently) are dropped. Telangana churches were not looked up for status, so all of them are kept.'),
    ('Duplicates', 'One row per Google place ID across both files.'),
    ('Seats', '2008 delimitation boundaries (LGD/ECI via ramSeraph/indian_admin_boundaries). The 7 mandals moved from Telangana to AP in 2014 are counted in Polavaram and Rampachodavaram seats.'),
    ('Districts', 'Current districts (AP 26, Telangana 33), from LGD mandal boundaries.'),
    ('Population', 'Census 2011 Primary Census Abstract by mandal (latest census). District = sum of its mandals; new mandals share their 2011 parent mandal by area.'),
    ('Seat population', "Each state's 2011 total spread over seats by each seat's share of registered voters (ECI: AP 2024, Telangana 2023). Area-weighting alone badly undercounts city seats; that figure is kept as pop_2011_area_weighted."),
    ('Rate', 'churches_per_1000 = churches / 2011 population x 1,000. Because population has grown since 2011, true rates today are somewhat lower.'),
]


def save_tables(st, dd, s, log, path_xlsx, path_csv):
    with pd.ExcelWriter(path_xlsx) as w:
        st.to_excel(w, sheet_name='States', index=False)
        dd.to_excel(w, sheet_name='Districts', index=False)
        s.to_excel(w, sheet_name='Seats', index=False)
        m = pd.DataFrame(METHOD, columns=['item', 'note'])
        m = pd.concat([m, pd.DataFrame([('Run log', json.dumps(log, default=str))], columns=['item', 'note'])])
        m.to_excel(w, sheet_name='Method', index=False)
    s.to_csv(path_csv, index=False)


def read_geo(path):
    """Read a .geojson.gz file."""
    import io
    with gzip.open(path) as f: return gpd.read_file(io.BytesIO(f.read()))


# ---------------- charts (1080 x 1350, 4:5, for phones)
def _fig():
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 13, 'text.color': INK})
    return plt.figure(figsize=(7.2, 9), dpi=150, facecolor='white')


def _head(fig, title, sub, source):
    fig.text(0.06, 0.955, title, fontsize=21, weight='bold', va='top')
    fig.text(0.06, 0.905, sub, fontsize=13, color=INK2, va='top', linespacing=1.4)
    fig.text(0.06, 0.025, source, fontsize=9.5, color=INK3, va='bottom', linespacing=1.4)


def _bins(v):
    """Five classes with rounded edges, from quantiles."""
    q = np.quantile(v, [0.2, 0.4, 0.6, 0.8])
    step = 0.01 if v.max() < 1 else 0.05 if v.max() < 3 else 0.1
    e = sorted(set(np.round(q / step) * step))
    return [x for x in e if v.min() < x < v.max()]


def map_png(s, seat_geo, dist_geo, state, out, source):
    g = seat_geo.merge(s[['ac_no_2008', 'churches', 'churches_per_1000']], on='ac_no_2008')
    g = g[g.state == state].to_crs(32644)
    dg = dist_geo[dist_geo.state == state].to_crs(32644)
    edges = _bins(g.churches_per_1000.values)
    k = np.digitize(g.churches_per_1000.values, edges)
    g['col'] = [RAMP[min(i, len(RAMP) - 1) + (len(RAMP) - 1 - len(edges))] for i in k]
    fig = _fig()
    ax = fig.add_axes([0.03, 0.13, 0.94, 0.72])
    g.plot(ax=ax, color=g.col, edgecolor='white', linewidth=0.5)
    dg.boundary.plot(ax=ax, color='white', linewidth=1.6)
    dg.boundary.plot(ax=ax, color='#6b6b6b', linewidth=0.45)
    ax.set_axis_off(); ax.set_aspect('equal')
    tot = s[s.state == state]
    per = tot.churches.sum() / tot.pop_2011.sum() * 1000
    _head(fig, f'Churches in {state}', f'{tot.churches.sum():,} churches on Google Maps, {per:.2f} per 1,000 people.\n'
          f'Shaded by churches per 1,000 people in each of {len(tot)} assembly seats.', source)
    cols = RAMP[len(RAMP) - 1 - len(edges):]
    lo = [g.churches_per_1000.min()] + edges
    hi = edges + [g.churches_per_1000.max()]
    labs = [f'{a:.2f} to {b:.2f}' for a, b in zip(lo, hi)]
    fig.legend(handles=[Patch(facecolor=c, edgecolor='#bbbbbb', linewidth=0.5, label=l) for c, l in zip(cols, labs)],
               loc='lower left', bbox_to_anchor=(0.05, 0.065), ncol=3, frameon=False, fontsize=11,
               title='Churches per 1,000 people (each class about a fifth of seats)', title_fontsize=11,
               alignment='left', handlelength=1.4, columnspacing=1.2)
    fig.savefig(out, dpi=150, facecolor='white'); plt.close(fig)


def _bars(ax, names, vals, fmt, vmax):
    y = np.arange(len(names))[::-1]
    ax.barh(y, vals, color=BAR, height=0.62)
    for yi, v in zip(y, vals):
        ax.text(v + vmax * 0.015, yi, fmt(v), va='center', fontsize=11.5, color=INK)
    ax.set_yticks(y); ax.set_yticklabels(names, fontsize=11.5)
    ax.set_xlim(0, vmax * 1.2); ax.set_xticks([])
    for sp in ('top', 'right', 'bottom'): ax.spines[sp].set_visible(False)
    ax.spines['left'].set_color('#bdbdbd'); ax.tick_params(axis='y', length=0, pad=6)


def top_bottom_png(s, state, out, source, n=10):
    t = s[s.state == state].sort_values('churches_per_1000', ascending=False)
    top, bot = t.head(n), t.tail(n).iloc[::-1]
    vmax = t.churches_per_1000.max()
    lab = lambda r: r.ac_name
    fig = _fig()
    a1 = fig.add_axes([0.40, 0.48, 0.52, 0.33]); a2 = fig.add_axes([0.40, 0.08, 0.52, 0.33])
    _bars(a1, [lab(r) for r in top.itertuples()], top.churches_per_1000.values, lambda v: f'{v:.2f}', vmax)
    _bars(a2, [lab(r) for r in bot.itertuples()], bot.churches_per_1000.values, lambda v: f'{v:.2f}', vmax)
    fig.text(0.06, 0.825, f'Highest {n} seats', fontsize=14, weight='bold')
    fig.text(0.06, 0.435, f'Lowest {n} seats', fontsize=14, weight='bold')
    _head(fig, f'{state} seats', f'Churches per 1,000 people: the {n} highest and {n} lowest\nof {len(t)} assembly seats.', source)
    fig.savefig(out, dpi=150, facecolor='white'); plt.close(fig)


def districts_png(dd, state, out, source):
    t = dd[dd.state == state].sort_values('churches_per_1000', ascending=False)
    fig = _fig()
    top_y = 0.85; h = top_y - 0.075
    ax = fig.add_axes([0.40, 0.075, 0.52, h])
    _bars(ax, list(t.district), t.churches_per_1000.values, lambda v: f'{v:.2f}', t.churches_per_1000.max())
    if len(t) > 28: ax.tick_params(axis='y', labelsize=10)
    for txt in ax.texts: txt.set_fontsize(10 if len(t) > 28 else 11.5)
    _head(fig, f'{state} districts', f'Churches per 1,000 people in each of {len(t)} districts.', source)
    fig.savefig(out, dpi=150, facecolor='white'); plt.close(fig)


# ---------------- thread text
def _f(x, d=2): return f'{x:.{d}f}'
def _n(x): return f'{int(round(x)):,}'


def thread_values(st, dd, s):
    v = {}
    both_n, both_p = st.churches.sum(), st.pop_2011.sum()
    v['BOTH_TOTAL'] = _n(both_n); v['BOTH_POP_M'] = _f(both_p / 1e6, 1)
    v['BOTH_PEOPLE_PER'] = _n(both_p / both_n) if both_n else 'n/a'
    for state, k in SHORT.items():
        r = st[st.state == state].iloc[0]
        v[f'{k}_TOTAL'] = _n(r.churches); v[f'{k}_PER1K'] = _f(r.churches_per_1000)
        v[f'{k}_PEOPLE_PER'] = _n(r.people_per_church) if r.churches else 'n/a'
        v[f'{k}_SEATS'] = str(int(r.seats)); v[f'{k}_DISTRICTS'] = str(int(r.districts))
        t = s[s.state == state].sort_values('churches_per_1000', ascending=False)
        for i in range(3):
            a, b = t.iloc[i], t.iloc[-1 - i]
            v[f'{k}_TOP_SEAT_{i+1}'] = a.ac_name; v[f'{k}_TOP_SEAT_{i+1}_PER1K'] = _f(a.churches_per_1000)
            v[f'{k}_BOTTOM_SEAT_{i+1}'] = b.ac_name; v[f'{k}_BOTTOM_SEAT_{i+1}_PER1K'] = _f(b.churches_per_1000)
        v[f'{k}_MOST_SEAT'] = t.sort_values('churches').iloc[-1].ac_name
        v[f'{k}_MOST_SEAT_N'] = _n(t.churches.max())
        u = dd[dd.state == state].sort_values('churches_per_1000', ascending=False)
        v[f'{k}_TOP_DISTRICT'] = u.iloc[0].district; v[f'{k}_TOP_DISTRICT_PER1K'] = _f(u.iloc[0].churches_per_1000)
        v[f'{k}_TOP_DISTRICT_N'] = _n(u.iloc[0].churches)
        v[f'{k}_BOTTOM_DISTRICT'] = u.iloc[-1].district; v[f'{k}_BOTTOM_DISTRICT_PER1K'] = _f(u.iloc[-1].churches_per_1000)
        v[f'{k}_MEDIAN_SEAT_PER1K'] = _f(t.churches_per_1000.median())
    return v


def fill_thread(template, values):
    """Fill {PLACEHOLDERS}; returns the text and a list of (post number, length) over 280."""
    text = re.sub(r'\{([A-Z0-9_]+)\}', lambda m: str(values.get(m.group(1), m.group(0))), template)
    posts = [p for p in re.split(r'\n(?=\d+/ )', text.split('\n\n', 1)[-1] if text.startswith('#') else text) if re.match(r'\d+/ ', p)]
    over = []
    for p in posts:
        body = '\n'.join(l for l in p.split('\n') if not l.startswith('[Image'))
        n = len(body.strip())
        if n > 280: over.append((p.split('/')[0], n))
    return text, over


# ---------------- Lok Sabha seat view (one picture and one post per Lok Sabha seat)
def pc_summary(s, seat_pc):
    """Add each assembly seat's Lok Sabha seat; return seats and a Lok Sabha table."""
    s = s.drop(columns=[c for c in ('pc_no', 'pc_name') if c in s]).merge(seat_pc, on='ac_no_2008', how='left')
    p = s.groupby(['state', 'pc_no', 'pc_name']).agg(churches=('churches', 'sum'), pop_2011=('pop_2011', 'sum'),
                                                     seats=('ac_no', 'size')).reset_index()
    p = rates(p, 'churches', 'pop_2011')
    p['rank_in_state'] = p.groupby('state').churches.rank(ascending=False, method='min').astype(int)
    return s, p.sort_values(['state', 'pc_no'])


DARK = '#0e3d7e'
RED = '#d7191c'   # numbers


def _headline(fig, title, sub, n, per1k):
    fig.text(0.06, 0.955, title, fontsize=25, weight='bold', va='top')
    fig.text(0.06, 0.895, sub, fontsize=14, color=INK2, va='top')
    fig.text(0.055, 0.85, f'{n:,}', fontsize=70 if n < 10000 else 54, weight='bold', color=RED, va='top')
    fig.text(0.06, 0.737, 'churches on Google Maps', fontsize=13, color=INK2, va='top')
    fig.text(0.06, 0.70, f'{per1k:.2f}', fontsize=28, weight='bold', color=RED, va='top')
    fig.text(0.215, 0.692, 'per 1,000 people', fontsize=13, color=INK2, va='top')


def _foot(fig, source, handle):
    fig.text(0.06, 0.022, source, fontsize=9.5, color=INK3, va='bottom', linespacing=1.4)
    fig.text(0.94, 0.022, handle, fontsize=17, weight='bold', color=INK, ha='right', va='bottom')


def _shade_legend(fig, cols, lo, hi, y):
    fig.legend(handles=[Patch(facecolor=c, edgecolor='#bbbbbb', linewidth=0.5, label=f'{a:.2f}-{b:.2f}') for c, a, b in zip(cols, lo, hi)],
               loc='lower left', bbox_to_anchor=(0.05, y), ncol=5, frameon=False, fontsize=9.5, handlelength=1.1,
               columnspacing=0.8, handletextpad=0.4, title='Map shade: churches per 1,000 people', title_fontsize=9.5, alignment='left')


def pc_png(s, p, d, seat_geo, state, pc_no, out, source, handle):
    t = s[(s.state == state) & (s.pc_no == pc_no)].sort_values('ac_no')
    r = p[(p.state == state) & (p.pc_no == pc_no)].iloc[0]
    edges = _bins(s[s.state == state].churches_per_1000.values)      # same colours for every seat in the state
    cols = RAMP[len(RAMP) - 1 - len(edges):]
    g = seat_geo[['ac_no_2008', 'geometry']].merge(t[['ac_no_2008', 'ac_no', 'churches', 'churches_per_1000']], on='ac_no_2008').to_crs(32644)
    g['col'] = [cols[i] for i in np.digitize(g.churches_per_1000.values, edges)]
    fig = _fig()
    ax = fig.add_axes([0.50, 0.64, 0.46, 0.25])
    g.plot(ax=ax, color=g.col, edgecolor='white', linewidth=1.2)
    for row in g.itertuples():
        pt = row.geometry.representative_point()
        ax.text(pt.x, pt.y, str(int(row.ac_no)), ha='center', va='center', fontsize=10, weight='bold', color=INK,
                bbox=dict(boxstyle='circle,pad=0.2', fc='white', ec='none', alpha=0.9))
    ax.set_axis_off(); ax.set_aspect('equal')
    _headline(fig, f'{r.pc_name} Lok Sabha', f'{state}: its 7 assembly seats', r.churches, r.churches_per_1000)
    y0, dy = 0.60, 0.040
    fig.text(0.13, y0, 'Assembly seat', fontsize=12, color=INK2)
    fig.text(0.74, y0, 'Churches', fontsize=12, color=INK2, ha='right')
    fig.text(0.94, y0, 'Per 1,000', fontsize=12, color=INK2, ha='right')
    fig.add_artist(plt.Line2D([0.06, 0.94], [y0 - 0.012, y0 - 0.012], color=GRID, lw=1))
    for i, row in enumerate(t.itertuples()):
        y = y0 - dy * (i + 1)
        fig.text(0.06, y, str(int(row.ac_no)), fontsize=15, color=INK2)
        fig.text(0.13, y, row.ac_name, fontsize=14)
        fig.text(0.74, y, f'{row.churches:,}', fontsize=21, weight='bold', color=RED, ha='right')
        fig.text(0.94, y, f'{row.churches_per_1000:.2f}', fontsize=15, weight='bold', color=INK, ha='right')
    lo = [s[s.state == state].churches_per_1000.min()] + edges
    hi = edges + [s[s.state == state].churches_per_1000.max()]
    tl = type_lines(d[(d.state == state) & d.ac_no_2008.isin(t.ac_no_2008)])
    _types_block(fig, d[(d.state == state) & d.ac_no_2008.isin(t.ac_no_2008)], 0.27, state)
    _shade_legend(fig, cols, lo, hi, 0.075)
    _foot(fig, source, handle)
    fig.savefig(out, dpi=150, facecolor='white'); plt.close(fig)


def state_png(p, d, pc_geo, state, out, source, handle):
    """Whole state by Lok Sabha seat: big total, map with numbers, every Lok Sabha seat's church count."""
    t = p[p.state == state].sort_values('pc_no')
    edges = _bins(t.churches_per_1000.values)
    cols = RAMP[len(RAMP) - 1 - len(edges):]
    g = pc_geo[pc_geo.state == state].merge(t[['pc_no', 'churches_per_1000']], on='pc_no').to_crs(32644)
    g['col'] = [cols[i] for i in np.digitize(g.churches_per_1000.values, edges)]
    fig = _fig()
    ax = fig.add_axes([0.53, 0.62, 0.45, 0.28])
    g.plot(ax=ax, color=g.col, edgecolor='white', linewidth=1)
    for row in g.itertuples():
        pt = row.geometry.representative_point()
        ax.text(pt.x, pt.y, str(int(row.pc_no)), ha='center', va='center', fontsize=8, weight='bold', color=INK,
                bbox=dict(boxstyle='circle,pad=0.15', fc='white', ec='none', alpha=0.9))
    ax.set_axis_off(); ax.set_aspect('equal')
    n, pop = t.churches.sum(), t.pop_2011.sum()
    _headline(fig, f'Churches in {state}', f'By Lok Sabha seat', n, n / pop * 1000)
    half = (len(t) + 1) // 2
    y0, dy = 0.60, 0.0255
    for i, row in enumerate(t.itertuples()):
        x = 0.06 if i < half else 0.53
        y = y0 - dy * (i % half)
        fig.text(x, y, f'{int(row.pc_no)}', fontsize=11, color=INK2)
        fig.text(x + 0.045, y, row.pc_name, fontsize=12)
        fig.text(x + 0.41, y, f'{row.churches:,}', fontsize=16, weight='bold', color=RED, ha='right')
    lo, hi = [t.churches_per_1000.min()] + edges, edges + [t.churches_per_1000.max()]
    tl = type_lines(d[d.state == state])
    _types_block(fig, d[d.state == state], 0.255, state)
    _shade_legend(fig, cols, lo, hi, 0.075)
    _foot(fig, source, handle)
    fig.savefig(out, dpi=150, facecolor='white'); plt.close(fig)


def state_thread(state, s, p, handle):
    """One thread per state: the whole state first, then one post per Lok Sabha seat (with its picture)."""
    k = SHORT[state].lower()
    t = p[p.state == state].sort_values('pc_no')
    n, pop = t.churches.sum(), t.pop_2011.sum()
    top = t.sort_values('churches', ascending=False).head(3)
    posts = [(f'Churches in {state}: I counted every church listed on Google Maps.\n\n'
              f'{n:,} churches, {n / pop * 1000:.2f} per 1,000 people (one for every {pop / n:,.0f}).\n\n'
              f'Most churches: ' + ', '.join(f'{r.pc_name} ({r.churches:,})' for r in top.itertuples()) +
              f'.\n\nA thread, all {len(t)} Lok Sabha seats.', f'state_{k}.png'),
             ('How: Google Maps places listed as churches, closed ones and duplicates removed, each placed in its assembly seat. '
              'These are listings, not an official count; small and house churches are often missing. '
              'Population is Census 2011, so real rates today are a bit lower.', None)]
    for r in t.itertuples():
        a = s[(s.state == state) & (s.pc_no == r.pc_no)].sort_values('ac_no')
        lines = '\n'.join(f'{x.ac_name}: {x.churches:,}' for x in a.itertuples())
        posts.append((f'{r.pc_name} Lok Sabha: {r.churches:,} churches, {r.churches_per_1000:.2f} per 1,000 people\n\n{lines}',
                      f'pc_{k}_{int(r.pc_no):02d}.png'))
    posts.append((f'That is all {len(t)} Lok Sabha seats in {state}. If you know a church that is missing or placed in the wrong seat, '
                  f'reply and I will check it. Follow {handle} for more data on AP and Telangana.', None))
    out, over = [], []
    for i, (txt, im) in enumerate(posts, 1):
        body = f'{i}/{len(posts)} {txt}'
        if len(body) > 280: over.append((i, len(body)))
        out.append(body + (f'\n[Image: {im}]' if im else ''))
    return f'# {state} thread. [Image] lines say which picture goes with that post; they are not part of the text.\n\n' + '\n\n'.join(out) + '\n', over


# ---------------- Colourful versions (dark background, bright map and numbers). Saved as *_color.png
# The same pictures work for any kind of place: set PLACE_WORD (e.g. 'temples') before drawing.
PLACE_WORD = 'churches'
PLACE_DATE = 'Dec 2026'
C_BG, C_BG2 = '#15123a', '#2a1660'
C_TXT, C_TXT2, C_TXT3 = '#ffffff', '#c9c3ee', '#8f88c4'
C_NUM, C_NUM2 = '#ffd23f', '#ff6b9a'
C_RAMP = ['#3b2f9e', '#7b2cbf', '#d6336c', '#f76707', '#ffd23f']   # violet -> pink -> orange -> yellow
C_TYPES = {'Pentecostal / Independent': '#ff6b9a', 'Pentecostal (original)': '#ff9f1c', 'Catholic': '#4cc9f0',
           'CSI, Lutheran, Methodist': '#7bd389', 'Baptist': '#b892ff', 'Other named churches': '#ffd23f',
           'Christian, type not clear': '#a3a0c8', 'No clue in name': '#6c6896'}


def _cfig():
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 13, 'text.color': C_TXT})
    fig = plt.figure(figsize=(7.2, 9), dpi=150, facecolor=C_BG)
    bg = fig.add_axes([0, 0, 1, 1], zorder=-10); bg.set_axis_off()
    g = np.linspace(0, 1, 256).reshape(-1, 1)
    from matplotlib.colors import LinearSegmentedColormap
    bg.imshow(g, aspect='auto', cmap=LinearSegmentedColormap.from_list('bg', [C_BG2, C_BG]), extent=[0, 1, 0, 1])
    band = fig.add_axes([0, 0.985, 1, 0.015], zorder=-5); band.set_axis_off()
    band.imshow(np.linspace(0, 1, 256).reshape(1, -1), aspect='auto',
                cmap=LinearSegmentedColormap.from_list('band', ['#4cc9f0', '#b892ff', '#ff6b9a', '#ff9f1c', '#ffd23f']))
    return fig


def _chead(fig, title, sub, n, per1k):
    fig.text(0.06, 0.955, title, fontsize=25, weight='bold', va='top', color=C_TXT)
    fig.text(0.06, 0.895, sub, fontsize=14, color=C_TXT2, va='top')
    fig.text(0.055, 0.85, f'{n:,}', fontsize=70 if n < 10000 else 54, weight='bold', color=C_NUM, va='top')
    fig.text(0.06, 0.737, f'{PLACE_WORD} on Google Maps', fontsize=13, color=C_TXT2, va='top')
    fig.text(0.06, 0.70, f'{per1k:.2f}', fontsize=28, weight='bold', color=C_NUM2, va='top')
    fig.text(0.215, 0.692, 'per 1,000 people', fontsize=13, color=C_TXT2, va='top')




def _cfoot(fig, source, handle):
    fig.text(0.06, 0.03, f'Google Maps listings, {PLACE_DATE} · Census 2011 · not an official count', fontsize=8.5, color=C_TXT3, va='bottom')
    fig.text(0.94, 0.025, handle, fontsize=16, weight='bold', color=C_BG, ha='right', va='bottom',
             bbox=dict(boxstyle='round,pad=0.45', fc=C_NUM, ec='none'))


def _cmap_layer(ax, g, labels, size):
    g.plot(ax=ax, color=g.col, edgecolor=C_BG, linewidth=1.3)
    for row, lab in zip(g.itertuples(), labels):
        pt = row.geometry.representative_point()
        ax.text(pt.x, pt.y, lab, ha='center', va='center', fontsize=size, weight='bold', color=C_BG,
                bbox=dict(boxstyle='circle,pad=0.2', fc='white', ec='none', alpha=0.95))
    ax.set_axis_off(); ax.set_aspect('equal')


def _clegend(fig, cols, lo, hi, y):
    leg = fig.legend(handles=[Patch(facecolor=c, edgecolor='none', label=f'{a:.2f}-{b:.2f}') for c, a, b in zip(cols, lo, hi)],
                     loc='lower left', bbox_to_anchor=(0.05, y), ncol=5, frameon=False, fontsize=9.5, handlelength=1.1,
                     columnspacing=0.8, handletextpad=0.4, title=f'Map colour: {PLACE_WORD} per 1,000 people', title_fontsize=9.5,
                     alignment='left', labelcolor=C_TXT2)
    leg.get_title().set_color(C_TXT2)


def _ctypes(fig, sub, y):
    tl = type_lines(sub)
    if tl is None: return
    fig.text(0.06, y, 'Church type (from the name)', fontsize=13, weight='bold', color=C_TXT)
    # one colourful bar of the mix, then the counts
    x0, w = 0.06, 0.88
    tot = sum(k for _, k, _ in tl) or 1
    for t, k, _ in tl:
        fig.add_artist(plt.Rectangle((x0, y - 0.026), w * k / tot, 0.014, color=C_TYPES[t], transform=fig.transFigure))
        x0 += w * k / tot
    for i, (t, k, pct) in enumerate(tl):
        x = 0.06 if i < 4 else 0.53
        yy = y - 0.026 - 0.025 * (i % 4 + 1)
        fig.text(x, yy + 0.003, '●', fontsize=11, color=C_TYPES[t])
        fig.text(x + 0.165, yy, f'{k:,}', fontsize=14, weight='bold', color=C_TYPES[t], ha='right')
        fig.text(x + 0.18, yy, t, fontsize=10.5, color=C_TXT2)


def _cbins(v):
    edges = _bins(v)
    return edges, C_RAMP[len(C_RAMP) - 1 - len(edges):]


def pc_png_color(s, p, d, seat_geo, state, pc_no, out, source, handle):
    t = s[(s.state == state) & (s.pc_no == pc_no)].sort_values('ac_no')
    r = p[(p.state == state) & (p.pc_no == pc_no)].iloc[0]
    edges, cols = _cbins(s[s.state == state].churches_per_1000.values)
    g = seat_geo[['ac_no_2008', 'geometry']].merge(t[['ac_no_2008', 'ac_no', 'churches_per_1000']], on='ac_no_2008').to_crs(32644)
    g['col'] = [cols[i] for i in np.digitize(g.churches_per_1000.values, edges)]
    fig = _cfig()
    _cmap_layer(fig.add_axes([0.50, 0.64, 0.46, 0.25]), g, [str(int(a)) for a in g.ac_no], 10)
    _chead(fig, f'{r.pc_name} Lok Sabha', f'{state}: its 7 assembly seats', r.churches, r.churches_per_1000)
    y0, dy = 0.60, 0.040
    fig.text(0.13, y0, 'Assembly seat', fontsize=12, color=C_TXT3)
    fig.text(0.74, y0, PLACE_WORD.capitalize(), fontsize=12, color=C_TXT3, ha='right')
    fig.text(0.94, y0, 'Per 1,000', fontsize=12, color=C_TXT3, ha='right')
    for i, row in enumerate(t.itertuples()):
        y = y0 - dy * (i + 1)
        col = cols[np.digitize([row.churches_per_1000], edges)[0]]
        fig.text(0.06, y, str(int(row.ac_no)), fontsize=13, weight='bold', color=C_BG,
                 bbox=dict(boxstyle='round,pad=0.25', fc=col, ec='none'))
        fig.text(0.13, y, row.ac_name, fontsize=14, color=C_TXT)
        fig.text(0.74, y, f'{row.churches:,}', fontsize=21, weight='bold', color=C_NUM, ha='right')
        fig.text(0.94, y, f'{row.churches_per_1000:.2f}', fontsize=15, weight='bold', color=C_NUM2, ha='right')
    sv = s[s.state == state].churches_per_1000
    _ctypes(fig, d[(d.state == state) & d.ac_no_2008.isin(t.ac_no_2008)], 0.27)
    _clegend(fig, cols, [sv.min()] + edges, edges + [sv.max()], 0.06)
    _cfoot(fig, source, handle)
    fig.savefig(out, dpi=150, facecolor=C_BG); plt.close(fig)


def state_png_color(p, d, pc_geo, state, out, source, handle):
    t = p[p.state == state].sort_values('pc_no')
    edges, cols = _cbins(t.churches_per_1000.values)
    g = pc_geo[pc_geo.state == state].merge(t[['pc_no', 'churches_per_1000']], on='pc_no').to_crs(32644)
    g['col'] = [cols[i] for i in np.digitize(g.churches_per_1000.values, edges)]
    fig = _cfig()
    _cmap_layer(fig.add_axes([0.53, 0.62, 0.45, 0.28]), g, [str(int(a)) for a in g.pc_no], 8)
    n, pop = t.churches.sum(), t.pop_2011.sum()
    _chead(fig, f'{PLACE_WORD.capitalize()} in {state}', 'By Lok Sabha seat', n, n / pop * 1000)
    half = (len(t) + 1) // 2
    for i, row in enumerate(t.itertuples()):
        x = 0.06 if i < half else 0.53
        y = 0.60 - 0.0255 * (i % half)
        col = cols[np.digitize([row.churches_per_1000], edges)[0]]
        fig.text(x, y + 0.004, '●', fontsize=11, color=col)
        fig.text(x + 0.03, y, f'{int(row.pc_no)}', fontsize=10, color=C_TXT3)
        fig.text(x + 0.07, y, row.pc_name, fontsize=12, color=C_TXT)
        fig.text(x + 0.41, y, f'{row.churches:,}', fontsize=16, weight='bold', color=C_NUM, ha='right')
    _ctypes(fig, d[d.state == state], 0.268)
    _clegend(fig, cols, [t.churches_per_1000.min()] + edges, edges + [t.churches_per_1000.max()], 0.06)
    _cfoot(fig, source, handle)
    fig.savefig(out, dpi=150, facecolor=C_BG); plt.close(fig)


def dots_png_color(d, seat_geo, pc_geo, state, out, handle, cell_km=2.0):
    """Whole state, every place as a small dot, coloured by how many places are near it (density)."""
    t = d[d.state == state]
    pts = gpd.GeoSeries(gpd.points_from_xy(t.lng, t.lat), crs=4326).to_crs(32644)
    x, y = pts.x.values, pts.y.values
    c = cell_km * 1000
    key = pd.Series(list(zip((x // c).astype(int), (y // c).astype(int))))
    dens = key.map(key.value_counts()).values                       # places in the same 2 km square
    edges = sorted(set(np.quantile(dens, [0.4, 0.65, 0.85, 0.95]).round()))
    cols = np.array(C_RAMP[len(C_RAMP) - 1 - len(edges):])
    k = np.digitize(dens, edges); order = np.argsort(dens)           # dense dots on top
    fig = _cfig()
    ax = fig.add_axes([0.02, 0.10, 0.96, 0.67])
    sg = seat_geo[seat_geo.state == state].to_crs(32644)
    pg = pc_geo[pc_geo.state == state].to_crs(32644)
    sg.plot(ax=ax, color='#221a52', edgecolor='#352d6e', linewidth=0.35)      # assembly seats, faint
    pg.boundary.plot(ax=ax, color='#5a519e', linewidth=0.7)                    # Lok Sabha seats
    pg.dissolve().boundary.plot(ax=ax, color='#7d74c9', linewidth=0.9)
    ax.scatter(x[order], y[order], s=2.2, c=cols[k[order]], linewidths=0, alpha=0.9)
    ax.set_axis_off(); ax.set_aspect('equal')
    one = {'churches': 'church'}.get(PLACE_WORD, PLACE_WORD[:-1] if PLACE_WORD.endswith('s') else PLACE_WORD)
    fig.text(0.06, 0.955, f'Every {one} in {state}',
             fontsize=25, weight='bold', va='top', color=C_TXT)
    fig.text(0.055, 0.90, f'{len(t):,}', fontsize=54, weight='bold', color=C_NUM, va='top')
    fig.text(0.06, 0.80, f'{PLACE_WORD} on Google Maps, one dot each. Brighter = more close together.\n'
             'Thin lines: assembly seats. Lighter lines: Lok Sabha seats.', fontsize=12, color=C_TXT2, va='top', linespacing=1.5)
    lo = [dens.min()] + edges; hi = [e - 1 for e in edges] + [dens.max()]
    leg = fig.legend(handles=[plt.Line2D([], [], marker='o', ls='', color=cc, markersize=7,
                                         label=f'{int(a)}' if a >= b else f'{int(a)}-{int(b)}') for cc, a, b in zip(cols, lo, hi)],
                     loc='lower left', bbox_to_anchor=(0.05, 0.065), ncol=5, frameon=False, fontsize=9.5, columnspacing=0.8,
                     handletextpad=0.2, title=f'{PLACE_WORD.capitalize()} within the same {cell_km:g} km square', title_fontsize=9.5,
                     alignment='left', labelcolor=C_TXT2)
    leg.get_title().set_color(C_TXT2)
    _cfoot(fig, '', handle)
    fig.savefig(out, dpi=150, facecolor=C_BG); plt.close(fig)
