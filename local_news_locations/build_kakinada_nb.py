import json
def md(s): return {"cell_type":"markdown","metadata":{},"source":s}
def code(s): return {"cell_type":"code","metadata":{},"execution_count":None,"outputs":[],"source":s}
cells=[
md("""# Kakinada district: all 2026 items from the full local news file
Reads the full 2026 file in your Drive (political-intell/local_news_2026) in parts and keeps every item whose place (RES2) is in Kakinada district.
Names that also exist in other districts (like Prathipadu) are kept only when the item's text names a Kakinada mandal.
Keeps all original columns and adds MATCH_RULE. Output: political-intell/local_news_locations/kakinada_2026_full.csv and kakinada_2026_summary.csv.
Run cell 1, then the test (cell 2), then the full run (cell 3)."""),
code("""# 1. Setup
from google.colab import drive; drive.mount('/content/drive')
import glob, os, re, pandas as pd
DRIVE = '/content/drive/MyDrive/political-intell'
files = glob.glob(f'{DRIVE}/local_news_2026/*_2026_all_fields.csv')
assert files, 'CSV not found in political-intell/local_news_2026'
SRC = files[0]
OUT = f'{DRIVE}/local_news_locations'; os.makedirs(OUT, exist_ok=True)
RAW = 'https://raw.githubusercontent.com/examiner234/political-intell/claude/project-thread-xz27uo/local_news_locations/'
names = pd.read_csv(RAW + 'kakinada_res2_names.csv')
SURE = set(names.loc[names['rule'].str.startswith('place is'), 'name'])
MAYBE = set(names['name']) - SURE
# Kakinada district's 21 mandals in Telugu (text check for names that also exist elsewhere)
MANDALS = ['కాకినాడ','పిఠాపురం','సామర్లకోట','పెద్దాపురం','గొల్లప్రోలు','తుని','జగ్గంపేట','పెదపూడి','కరప','ఏలేశ్వరం',
           'శంఖవరం','కోటనందూరు','కిర్లంపూడి','గండేపల్లి','రౌతులపూడి','తాళ్లరేవు','తొండంగి','కాజులూరు','కొత్తపల్లి','ప్రత్తిపాడు','ఉప్పాడ']
RX = re.compile('|'.join(MANDALS))
print(f'file {os.path.getsize(SRC)/1e9:.1f} GB; {len(SURE)} Kakinada names, {len(MAYBE)} shared names checked by text')

def pick(df):
    df = df.copy()
    sure = df['RES2'].isin(SURE)
    text = (df['POST_TITLE'].fillna('') + ' ' + df['LONG_DESCRIPTION'].fillna('')).str.replace('\\u200c', '', regex=False)
    maybe = df['RES2'].isin(MAYBE) & text.str.contains(RX)
    df['MATCH_RULE'] = ''
    df.loc[sure, 'MATCH_RULE'] = 'place in Kakinada'
    df.loc[maybe, 'MATCH_RULE'] = 'shared place name, text names a Kakinada mandal'
    return df[sure | maybe]"""),
code("""# 2. Small test: first 200,000 rows
test = pd.read_csv(SRC, nrows=200_000, dtype=str)
print('columns:', len(test.columns))
k = pick(test)
print('Kakinada items in first 200,000 rows:', len(k))
print(k['MATCH_RULE'].value_counts().to_dict())
k['RES2'].value_counts().head(15)"""),
code("""# 3. Full run (about 10-15 minutes)
path = f'{OUT}/kakinada_2026_full.csv'
if os.path.exists(path): os.remove(path)
n = 0; parts = []
for i, part in enumerate(pd.read_csv(SRC, dtype=str, chunksize=200_000)):
    k = pick(part)
    k.to_csv(path, mode='a', header=(n == 0), index=False)
    n += len(k); parts.append(k[['RES2', 'MATCH_RULE', 'PUBLISH_DATE']])
    if i % 5 == 0: print('rows read:', (i + 1) * 200_000, '| Kakinada items so far:', n)
s = pd.concat(parts)
summary = s.groupby(['RES2', 'MATCH_RULE']).size().rename('items').reset_index().sort_values('items', ascending=False)
summary.to_csv(f'{OUT}/kakinada_2026_summary.csv', index=False)
print('Kakinada 2026 items:', n, '| by rule:', s['MATCH_RULE'].value_counts().to_dict())
print('dates:', s['PUBLISH_DATE'].min(), 'to', s['PUBLISH_DATE'].max())
print('saved: political-intell/local_news_locations/kakinada_2026_full.csv')
summary.head(25)"""),
]
nb={"cells":cells,"metadata":{"kernelspec":{"name":"python3","display_name":"Python 3"},"colab":{"provenance":[]}},"nbformat":4,"nbformat_minor":5}
json.dump(nb,open('kakinada_2026_full.ipynb','w'),ensure_ascii=False,indent=1)
