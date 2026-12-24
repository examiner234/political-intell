import json, sys, tempfile, random, os, gzip, shutil
sys.path.insert(0,'/home/user/pi/churches'); sys.path.insert(0,'/home/user/nb')
import test_core as tc
random.seed(7)
tc.truth.clear(); tc.truth.update({f'G{i}': (15.0+random.random()*0.75, 73.7+random.random()*0.5) for i in range(1500)})
tc.truth.update({f'P{i}': (15.49+random.random()*0.01, 73.82+random.random()*0.01) for i in range(150)})
out=tempfile.mkdtemp()
with gzip.open('geo/districts_india.geojson.gz') as a, open('/tmp/di.geojson','wb') as b: shutil.copyfileobj(a,b)
code=[c['source'] for c in json.load(open('india_ids.ipynb'))['cells'] if c['cell_type']=='code']
g={}
exec(code[0].replace("'/content/drive/MyDrive/political-intell/india_places'", repr(out)), g)
exec("import json, requests, geopandas as gpd, pandas as pd\nimport church_core as cc\nmeta=json.load(open('geo/grid_meta.json'))\ndistricts=gpd.read_file('/tmp/di.geojson')", g)
exec(code[2].replace("API_KEY = getpass('Paste your Google Maps API key: ')","API_KEY='K'").replace("session = requests.Session()",""), g)
g['session']=tc.Fake(); g['QPM']=10**6
exec(code[3], g)
exec(code[3], g)   # rerun: nothing left
g['TYPES']=[('church','church','church')]; g['STATES']=['Goa','Puducherry']
exec(code[4], g); exec(code[5], g)
print(os.listdir(out))
db=cc_db=g['cc'].open_db(out+'/india_church.sqlite')
sq=db.execute("select s,w,n,e from tasks where status in ('done','capped')").fetchall()
inside={k for k,(la,ln) in tc.truth.items() if any(s<=la<n and w<=ln<e for s,w,n,e in sq)}
got={r[0] for r in db.execute('select place_id from places')}
print('inside searched squares', len(inside), 'found', len(got&inside), 'missed', len(inside-got))
