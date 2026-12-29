"""Load the local short-news CSV into SQLite and tag each item with its place.
Raw first: every CSV column is kept as-is in table items_raw. Table items adds the article ID
(LN-YYYYMMDD-POST_ID) and the place found. Nothing is sent to any AI here.
Run: python3 load_items.py <news csv> <places_kakinada.csv> <out sqlite> [<out places csv>]"""
import sys, csv, sqlite3, collections
import pandas as pd
from match_places import Matcher

def article_id(row):
    return f"LN-{row['PUBLISH_DATE'].replace('-', '')}-{row['POST_ID']}"

def tag(df, matcher):
    out = []
    for _, r in df.iterrows():
        p, src, review, hits = matcher.match(r['POST_TITLE'], r['LONG_DESCRIPTION'])
        p = p or {}
        out.append(dict(article_id=article_id(r), post_id=r['POST_ID'], date=r['PUBLISH_DATE'], time=r['POST_GMT'],
                        title=r['POST_TITLE'].strip(), text=r['LONG_DESCRIPTION'].strip(), image_url=r['FULL_IMG_URL'] or r['NORMAL_IMG_URL'],
                        video_url=r['VIDEO_URL'], writer=r['WRITER_NAME'], desk_area=r['RES2'],
                        place=p.get('name_en', ''), place_level=p.get('level', ''), place_id=p.get('place_id', ''),
                        mandal=p.get('mandal', ''), ac=p.get('ac', ''), pc=p.get('pc', ''),
                        place_found_in=src, needs_review=int(bool(review)),
                        other_fits='; '.join(sorted({f"{h['name_en']} ({h['mandal']})" for h in hits})) if review else ''))
    return pd.DataFrame(out)

if __name__ == '__main__':
    news, places, db = sys.argv[1:4]
    df = pd.read_csv(news, dtype=str, keep_default_na=False)
    con = sqlite3.connect(db)
    df.to_sql('items_raw', con, if_exists='replace', index=False)          # raw, untouched
    items = tag(df, Matcher(places))
    items.to_sql('items', con, if_exists='replace', index=False)
    con.execute('CREATE UNIQUE INDEX IF NOT EXISTS ix_items_id ON items(article_id)')
    con.commit(); con.close()
    if len(sys.argv) > 4:
        items.drop(columns=['text']).to_csv(sys.argv[4], index=False)
    lv = items.place_level.replace('', 'none').value_counts()
    print(len(items), 'items'); print(lv.to_string()); print('needs review', items.needs_review.sum())
