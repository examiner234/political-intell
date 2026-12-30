"""Assemble a single-file page: head.html + body.html (citations written as [post_id]) + ITEMS + tail.js.
Citations become numbered refs with a sources list, like the 2025 pages (refs.py)."""
import sys, re, json, html
sys.path.insert(0, '/mnt/project-files/kakinada_news/out')
from scrub import clean, left
MON = ['జనవరి','ఫిబ్రవరి','మార్చి','ఏప్రిల్','మే','జూన్','జూలై','ఆగస్టు','సెప్టెంబర్','అక్టోబర్','నవంబర్','డిసెంబర్']


def build(items, head, body, tail, dst, extra_ids=None):
    T = {i['i'].rsplit('-', 1)[1]: i for i in items}
    order, bad = {}, []

    def num(m):
        pids = re.findall(r'\d{7,9}', m.group(1)); out = ''
        for p in pids:
            if p not in T: bad.append(p); continue
            it = T[p]
            if p not in order: order[p] = len(order) + 1
            out += f'<sup class="ref"><a href="#{it["i"]}" title="{html.escape(it["t"], quote=True)}">{order[p]}</a></sup>'
        return out
    body = re.sub(r'\s*\[((?:\d{7,9}[\s,]*)+)\]', num, body)
    refs = '<section class="band"><div class="wrap"><h2>మూలాలు</h2><p class="sub">పైన చిన్న అంకెలు ఈ జాబితాలోని వార్తలు. నొక్కితే పూర్తి వార్త తెరుచుకుంటుంది.</p><ol class="refs">'
    for p, n in sorted(order.items(), key=lambda x: x[1]):
        it = T[p]; y, m, d = it['d'].split('-')
        refs += f'<li><a href="#{it["i"]}">{int(d)} {MON[int(m)-1]}: {html.escape(it["t"])}</a></li>'
    refs += '</ol></div></section>\n'
    page = head + body + refs + '<script>\nconst ITEMS = ' + json.dumps(items, ensure_ascii=False) + ';\n' + tail
    page = clean(page)
    assert not left(page), left(page)
    open(dst, 'w', encoding='utf-8').write(page)
    print(dst, 'refs', len(order), 'missing cites', bad, 'bytes', len(page))
    return order
