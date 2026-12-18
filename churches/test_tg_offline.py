import json, sys, tempfile, random
sys.path.insert(0,'/home/user/pi/churches'); sys.path.insert(0,'/home/user/nb')
import test_core as tc
random.seed(3)
# synthetic churches over the Eluru / Bhadradri border area
tc.truth.clear(); tc.truth.update({f'X{i}': (17.0+random.random()*0.9, 80.6+random.random()*1.0) for i in range(4000)})
out=tempfile.mkdtemp()
def run(nbfile, district):
    code=[c['source'] for c in json.load(open(nbfile))['cells'] if c['cell_type']=='code']
    g={}
    exec(code[0].replace("DISTRICTS   = []",f"DISTRICTS   = [{district!r}]").replace("'/content/drive/MyDrive/political-intell/churches'", repr(out)), g)
    exec("import json, requests, geopandas as gpd, pandas as pd\nimport church_core as cc\nmeta=json.load(open('geo/grid_meta.json'))\nmandals=gpd.read_file('geo/mandals_ap_tg.geojson')", g)
    g['API_KEY']='K'; g['session']=tc.Fake(); g['QPM']=10**6
    for c in code[3:8]: exec(c, g)
    exec(code[8].replace('/content/geo/','geo/'), g)
    return g
a=run('churches_ap_tg.ipynb','Eluru'); calls_a=a['session'].calls
t=run('churches_tg.ipynb','Bhadradri Kothagudem')
import pandas as pd, os
print(sorted(os.listdir(out)))
ap=pd.read_csv(out+'/churches_ap_tg.csv'); tg=pd.read_csv(out+'/churches_tg.csv')
print('ap csv', len(ap), ap.state.value_counts().to_dict(), '| tg csv', len(tg), tg.state.value_counts().to_dict())
print('usage', t['db'].execute('select * from usage').fetchall())
print('details rows', t['db'].execute('select count(*) from details').fetchone()[0], 'places', t['db'].execute('select count(*) from places').fetchone()[0])
