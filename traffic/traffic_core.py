# Road traffic pilot: shared code (embedded into the Colab notebook by build_traffic_nb.py)
import math, json, time, datetime as dt

LAT0, LNG0 = 12.5, 76.5
DLAT, DLNG = 0.004521858664785574, 0.004684463316321425   # same 500 m grid as geo/cells_500m
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
SPEED_SCORE = {'NORMAL': 0, 'SLOW': 1, 'TRAFFIC_JAM': 2}


def cell_id(lat, lng):
    return f"{int((lat - LAT0) // DLAT)}_{int((lng - LNG0) // DLNG)}"


def hav(a, b):
    """metres between (lat,lng) points"""
    R = 6371008.8
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def cumdist(pts):
    d = [0.0]
    for i in range(1, len(pts)):
        d.append(d[-1] + hav(pts[i - 1], pts[i]))
    return d


def point_at(pts, cd, s):
    """point at distance s (m) along polyline"""
    if s <= 0:
        return pts[0]
    if s >= cd[-1]:
        return pts[-1]
    i = max(1, next(k for k in range(1, len(cd)) if cd[k] >= s))
    seg = cd[i] - cd[i - 1] or 1e-9
    f = (s - cd[i - 1]) / seg
    a, b = pts[i - 1], pts[i]
    return (a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1]))


def sub_line(pts, cd, s0, s1):
    out = [point_at(pts, cd, s0)]
    out += [pts[k] for k in range(len(pts)) if s0 < cd[k] < s1]
    out.append(point_at(pts, cd, s1))
    return out


def decode_polyline(enc):
    pts, i, lat, lng = [], 0, 0, 0
    while i < len(enc):
        vals = []
        for _ in range(2):
            shift = res = 0
            while True:
                b = ord(enc[i]) - 63
                i += 1
                res |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            vals.append(~(res >> 1) if res & 1 else res >> 1)
        lat += vals[0]
        lng += vals[1]
        pts.append((lat / 1e5, lng / 1e5))
    return pts


def merge_ways(ways):
    """ways: list of dict(id, highway, name, ref, pts). Joins ways that share an end node
    and the same name/ref and class family into longer lines."""
    def fam(h):
        return h.replace('_link', '')
    def key(w):
        return (fam(w['highway']), w.get('ref') or w.get('name') or f"way{w['id']}")
    groups = {}
    for w in ways:
        groups.setdefault(key(w), []).append(w)
    lines = []
    for (hw, nm), ws in groups.items():
        pool = [list(w['pts']) for w in ws]
        ids = [[w['id']] for w in ws]
        merged = True
        while merged:
            merged = False
            for i in range(len(pool)):
                for j in range(i + 1, len(pool)):
                    a, b = pool[i], pool[j]
                    if a[-1] == b[0]:
                        n = a + b[1:]
                    elif b[-1] == a[0]:
                        n = b + a[1:]
                    elif a[-1] == b[-1]:
                        n = a + b[::-1][1:]
                    elif a[0] == b[0]:
                        n = a[::-1] + b[1:]
                    else:
                        continue
                    pool[i] = n
                    ids[i] = ids[i] + ids[j]
                    del pool[j], ids[j]
                    merged = True
                    break
                if merged:
                    break
        for p, i in zip(pool, ids):
            lines.append({'highway': hw, 'name': nm, 'osm_ids': i, 'pts': p})
    return lines


def cut_routes(lines, route_km=3.0, min_m=400):
    """cut merged lines into routes of at most route_km; drop pieces shorter than min_m"""
    routes = []
    for ln in lines:
        cd = cumdist(ln['pts'])
        L = cd[-1]
        if L < min_m:
            continue
        n = max(1, math.ceil(L / (route_km * 1000)))
        step = L / n
        for k in range(n):
            s0, s1 = k * step, (k + 1) * step
            pts = sub_line(ln['pts'], cd, s0, s1)
            routes.append({'route_id': f"{ln['highway'][:3]}_{ln['osm_ids'][0]}_{k}",
                           'highway': ln['highway'], 'name': ln['name'],
                           'len_m': round(s1 - s0), 'pts': pts})
    return routes


def via_points(pts, every_m=500, max_n=25):
    """intermediate via points that keep Google on our road"""
    cd = cumdist(pts)
    L = cd[-1]
    n = min(max_n, max(0, int(L // every_m) - 1))
    if n == 0:
        return []
    return [point_at(pts, cd, L * (k + 1) / (n + 1)) for k in range(n)]


def route_body(route, depart_utc_iso):
    ll = lambda p: {'location': {'latLng': {'latitude': p[0], 'longitude': p[1]}}}
    vias = [dict(ll(p), via=True) for p in via_points(route['pts'])]
    return {
        'origin': ll(route['pts'][0]),
        'destination': ll(route['pts'][-1]),
        'intermediates': vias,
        'travelMode': 'DRIVE',
        'routingPreference': 'TRAFFIC_AWARE_OPTIMAL',
        'trafficModel': 'BEST_GUESS',
        'departureTime': depart_utc_iso,
        'extraComputations': ['TRAFFIC_ON_POLYLINE'],
    }


FIELD_MASK = ('routes.distanceMeters,routes.duration,routes.staticDuration,'
              'routes.polyline.encodedPolyline,routes.travelAdvisory.speedReadingIntervals')


def secs(v):
    return float(str(v).rstrip('s')) if v not in (None, '') else None


def segments_from_response(resp, route, seg_m=500):
    """split the returned route into seg_m pieces; share of each piece that Google calls
    NORMAL / SLOW / TRAFFIC_JAM, and a 0-2 congestion score"""
    r = (resp.get('routes') or [None])[0]
    if not r:
        return [], {'status': 'no_route'}
    pts = decode_polyline(r['polyline']['encodedPolyline'])
    cd = cumdist(pts)
    L = cd[-1]
    ivs = (r.get('travelAdvisory') or {}).get('speedReadingIntervals') or []
    spans = []
    for iv in ivs:
        a = iv.get('startPolylinePointIndex', 0)
        b = iv.get('endPolylinePointIndex', len(pts) - 1)
        spans.append((cd[a], cd[min(b, len(pts) - 1)], iv.get('speed', 'NORMAL')))
    dur, sdur = secs(r.get('duration')), secs(r.get('staticDuration'))
    meta = {'status': 'ok' if spans else 'no_intervals', 'route_m': round(L),
            'asked_m': route['len_m'], 'duration_s': dur, 'static_s': sdur,
            'delay_ratio': round(dur / sdur, 3) if dur and sdur else None}
    out = []
    nseg = max(1, round(L / seg_m))
    step = L / nseg
    for k in range(nseg):
        s0, s1 = k * step, (k + 1) * step
        share = {'NORMAL': 0.0, 'SLOW': 0.0, 'TRAFFIC_JAM': 0.0}
        for a, b, sp in spans:
            ov = min(b, s1) - max(a, s0)
            if ov > 0:
                share[sp] = share.get(sp, 0) + ov
        tot = sum(share.values())
        mid = point_at(pts, cd, (s0 + s1) / 2)
        row = {'seg_id': f"{route['route_id']}_{k}", 'route_id': route['route_id'],
               'highway': route['highway'], 'road': route['name'], 'len_m': round(step),
               'mid_lat': round(mid[0], 6), 'mid_lng': round(mid[1], 6),
               'cell_500m': cell_id(*mid)}
        if tot > 0:
            row.update(share_normal=round(share['NORMAL'] / tot, 3),
                       share_slow=round(share['SLOW'] / tot, 3),
                       share_jam=round(share['TRAFFIC_JAM'] / tot, 3),
                       congestion=round((share['SLOW'] + 2 * share['TRAFFIC_JAM']) / tot, 3))
        else:
            row.update(share_normal=None, share_slow=None, share_jam=None, congestion=None)
        out.append(row)
    return out, meta


def departures_for(dates, hours):
    """dates: {'Tue': '2027-01-19', ...} (IST calendar dates); hours: IST hours"""
    out = []
    for d, ds in dates.items():
        y, m, dd = map(int, ds.split('-'))
        for h in hours:
            t = dt.datetime(y, m, dd, h, 0, tzinfo=IST)
            out.append({'slot': f"{d}_{h:02d}", 'day_type': d, 'hour': h, 'date': ds,
                        'depart_utc': t.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')})
    return out


def next_departures(day_names, hours, min_days_ahead=7, now=None):
    """future IST times (a normal week at least min_days_ahead out), as UTC ISO strings"""
    now = now or dt.datetime.now(IST)
    wd = {'Mon': 0, 'Tue': 1, 'Wed': 2, 'Thu': 3, 'Fri': 4, 'Sat': 5, 'Sun': 6}
    out = []
    for d in day_names:
        base = (now + dt.timedelta(days=min_days_ahead)).date()
        while base.weekday() != wd[d]:
            base += dt.timedelta(days=1)
        for h in hours:
            t = dt.datetime(base.year, base.month, base.day, h, 0, tzinfo=IST)
            out.append({'slot': f"{d}_{h:02d}", 'day_type': d, 'hour': h, 'date': str(base),
                        'depart_utc': t.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')})
    return out
