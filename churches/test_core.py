import random, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(__file__))
import church_core as cc
random.seed(1)
FAKE_REJECT_OPENING = True
# truth: 3000 spread + 800 in a 1 km town
truth = {f'P{i}': (16.0 + random.random()*0.4, 81.0 + random.random()*0.4) for i in range(3000)}
truth.update({f'T{i}': (16.2 + random.random()*0.009, 81.2 + random.random()*0.009) for i in range(800)})
class Resp:
    def __init__(s, code, j): s.status_code, s._j, s.text = code, j, json.dumps(j)
    def json(s): return s._j
class Fake:
    def __init__(s, fail_after=None): s.calls = 0; s.fail_after = fail_after; s.tokens = {}
    def post(s, url, json=None, headers=None, timeout=None):
        s.calls += 1
        if s.fail_after and s.calls > s.fail_after: raise KeyboardInterrupt('simulated disconnect')
        assert headers['X-Goog-FieldMask'] == 'places.id,nextPageToken'
        if random.random() < 0.02: return Resp(429, {'error': 'rate'})
        if 'pageToken' in json: ids = s.tokens.pop(json['pageToken'])
        else:
            r = json['locationRestriction']['rectangle']; lo, hi = r['low'], r['high']
            ids = [k for k, (la, ln) in truth.items() if lo['latitude'] <= la < hi['latitude'] and lo['longitude'] <= ln < hi['longitude']]
            random.shuffle(ids); ids = ids[:60]
        page, rest = ids[:20], ids[20:]
        out = {'places': [{'id': i} for i in page]} if page else {}
        if rest: t = f'tok{s.calls}'; s.tokens[t] = rest; out['nextPageToken'] = t
        return Resp(200, out)
    def get(s, url, headers=None, params=None, timeout=None):
        s.calls += 1
        if params:  # geocoding
            la, ln = truth[params['place_id']]
            return Resp(200, {'status': 'OK', 'results': [{'geometry': {'location': {'lat': la, 'lng': ln}}, 'formatted_address': 'x', 'types': ['church']}]})
        pid = url.rsplit('/', 1)[1]; la, ln = truth[pid]
        if 'displayName' in headers['X-Goog-FieldMask']:
            if 'openingDate' in headers['X-Goog-FieldMask'] and FAKE_REJECT_OPENING: return Resp(400, {'error': {'message': 'Invalid field: openingDate'}})
            return Resp(200, {'id': pid, 'displayName': {'text': 'Church '+pid}, 'businessStatus': 'OPERATIONAL', 'location': {'latitude': 1, 'longitude': 2},
                              'googleMapsUri': 'https://maps.google.com/?cid=1', 'accessibilityOptions': {'wheelchairAccessibleEntrance': True},
                              'photos': [{'name': 'x'}, {'name': 'y'}], 'primaryTypeDisplayName': {'text': 'Church'}, 'utcOffsetMinutes': 330})
        return Resp(200, {'id': pid, 'location': {'latitude': la, 'longitude': ln}, 'formattedAddress': 'a', 'plusCode': {'globalCode': 'G'}, 'types': ['church']})
def main():
    d = tempfile.mkdtemp(); db = cc.open_db(d + '/t.sqlite')
    # 2 km start grid over 0.4 x 0.4 deg box (approx)
    dl, dn = 0.0045218*4, 0.0046845*4
    rects = [(16.0 + i*dl, 81.0 + j*dn, 16.0 + (i+1)*dl, 81.0 + (j+1)*dn) for i in range(int(0.4/dl)+1) for j in range(int(0.4/dn)+1)]
    cc.add_tasks(db, rects, 'church', 2.0)
    f = Fake(fail_after=400)
    try: cc.run_search(db, f, 'K', 'church', 'church', qpm=100000, workers=4, log_every=0)
    except KeyboardInterrupt: print('interrupted after', f.calls, 'calls; places so far', db.execute('select count(*) from places').fetchone()[0])
    db.close(); db = cc.open_db(d + '/t.sqlite')
    f2 = Fake(); cc.run_search(db, f2, 'K', 'church', 'church', qpm=100000, workers=4, log_every=0)
    got = {r[0] for r in db.execute('select place_id from places')}
    st = dict(db.execute('select status,count(*) from tasks group by status').fetchall())
    print('statuses', st, 'found', len(got), 'of', len(truth), 'missing', len(set(truth) - got))
    print('summary', cc.summary(db, 3000, 500))
    n, left = cc.run_coords(db, f2, 'K', details_cap=3000, geocode_cap=500, qpm=100000, workers=4)
    print('coords', n, 'left for next month', left, dict(db.execute('select source,count(*) from details group by source').fetchall()))
    print('usage', db.execute('select * from usage').fetchall())
    bad = [p for p, la, ln in db.execute('select place_id,lat,lng from details') if abs(truth[p][0]-la) > 1e-9]
    print('coordinate mismatches', len(bad))
    # rerun coords: should do nothing more this month (caps reached)
    print('rerun', cc.run_coords(db, f2, 'K', details_cap=3000, geocode_cap=500, qpm=100000))
    print('names', cc.run_names(db, f2, 'K', names_cap=100, qpm=100000), cc.run_names(db, f2, 'K', names_cap=100, qpm=100000), db.execute('select * from names limit 1').fetchall())
    print('pro columns', cc.pro_columns(db).head(2).to_dict('records'))
    print('summary after', cc.summary(db, 3000, 500))

if __name__ == '__main__':
    main()
