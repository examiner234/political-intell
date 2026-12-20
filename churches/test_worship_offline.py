import json, sys, tempfile, random, os
sys.path.insert(0,'/home/user/pi/churches'); sys.path.insert(0,'/home/user/nb')
import test_core as tc
random.seed(5)
# dense temples near a town, sparse elsewhere, in Krishna district area
tc.truth.clear(); tc.truth.update({f'T{i}': (16.1+random.random()*0.6, 80.6+random.random()*0.8) for i in range(5000)})
tc.truth.update({f'D{i}': (16.5+random.random()*0.02, 80.62+random.random()*0.02) for i in range(400)})
out=tempfile.mkdtemp()
code=[c['source'] for c in json.load(open('/home/user/pi/churches/worship_ids_ap.ipynb'))['cells'] if c['cell_type']=='code']
g={}
exec(code[0].replace("DISTRICTS = []","DISTRICTS = ['Krishna']").replace("'/content/drive/MyDrive/political-intell/churches'", repr(out)), g)
exec("import json, requests, geopandas as gpd, pandas as pd\nimport church_core as cc\nmeta=json.load(open('geo/grid_meta.json'))\nmandals=gpd.read_file('geo/mandals_ap_tg.geojson')", g)
g['API_KEY']='K'; g['session']=tc.Fake(); g['QPM']=10**6
exec(code[3], g); exec(code[4].replace('/content/geo/','geo/'), g)
import pandas as pd
o=pd.read_csv(out+'/temples_mosques_ap_ids.csv'); print(sorted(os.listdir(out))); print(len(o), o.type.value_counts().to_dict(), o.columns.tolist()[:12])
print('max square split', o.square_km.min(), 'calls', g['session'].calls)
