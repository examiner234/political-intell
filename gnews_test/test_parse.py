"""Offline check of the feed parser on a hand-written sample in Google News RSS shape."""
from gnews import feed_url, parse_feed

SAMPLE = b"""<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>t</title>
<item><title>Naidu sworn in as CM - The Hindu</title>
<link>https://news.google.com/rss/articles/CBMiXYZ?oc=5</link>
<guid isPermaLink="false">CBMiXYZ</guid><pubDate>Wed, 12 Jun 2024 07:30:00 GMT</pubDate>
<description>&lt;a href="x"&gt;y&lt;/a&gt;</description><source url="https://www.thehindu.com">The Hindu</source></item>
</channel></rss>"""

items = parse_feed(SAMPLE)
assert items[0]["published"] == "2024-06-12T07:30:00+00:00", items
assert items[0]["source_name"] == "The Hindu" and items[0]["guid"] == "CBMiXYZ"
u = feed_url("చంద్రబాబు", "2024-06-03", "2024-06-06", "te")
assert "ceid=IN%3Ate" in u and "after%3A2024-06-03" in u, u
print("parser ok"); print(u)
