"""Build pages from page_data.v1 JSON files with the shared template and style.

    python3 build_pages.py DATA.json OUT.html [--scrub /path/to/scrub.py]

Every page gets the same templates/page.html.j2, templates/style.css and templates/app.js;
only the data file changes. The data file is checked against schemas/page_data.v1.json,
and inline html fields may hold only <b>, <i>, <br> and citation links (<a class="ref" href="#LN-...">).
--scrub loads a module with clean(text) and left(text) and runs the finished page through it.
"""
import json, re, sys, unicodedata, importlib.util
from pathlib import Path
import jinja2, jsonschema

HERE = Path(__file__).parent
TEMPLATE_VERSION = 'v1'
MON = ['జనవరి', 'ఫిబ్రవరి', 'మార్చి', 'ఏప్రిల్', 'మే', 'జూన్', 'జూలై', 'ఆగస్టు', 'సెప్టెంబర్', 'అక్టోబర్', 'నవంబర్', 'డిసెంబర్']
ALLOWED = re.compile(r'</?(?:b|i)>|<br>|<a class="ref" href="#LN-\d{8}-\d+">|</a>')
HTML_KEYS = {'lede', 'role', 'body', 'html'}


def check_inline(d, path='$'):
    """Fail if an inline html field holds any tag outside the allowed few."""
    if isinstance(d, dict):
        for k, v in d.items():
            if k in HTML_KEYS and isinstance(v, str):
                bad = [t for t in re.findall(r'<[^>]*>', v) if not ALLOWED.fullmatch(t)]
                if bad: raise ValueError(f'{path}.{k}: tag not allowed: {bad[:3]}')
            elif k in ('points', 'items') and isinstance(v, list) and v and isinstance(v[0], str):
                for n, s in enumerate(v): check_inline({'html': s}, f'{path}.{k}[{n}]')
            else:
                check_inline(v, f'{path}.{k}')
    elif isinstance(d, list):
        for n, v in enumerate(d): check_inline(v, f'{path}[{n}]')


def first_syllable(s):
    s = s.strip(); out = s[:1]
    for ch in s[1:]:
        if unicodedata.category(ch).startswith('M') or ch == '\u200c': out += ch
        else: break
    return out


def when(it):
    y, m, d = it['date'].split('-')
    return f'{int(d)} {MON[int(m) - 1]}'


def build(data_path, out_path, scrub=None):
    d = json.loads(Path(data_path).read_text(encoding='utf-8'))
    jsonschema.validate(d, json.loads((HERE / 'schemas/page_data.v1.json').read_text(encoding='utf-8')))
    check_inline(d)
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(HERE / 'templates'), autoescape=True, trim_blocks=False)
    env.filters['when'] = when
    items = d['items']
    page = env.get_template('page.html.j2').render(
        d=d, css=(HERE / 'templates/style.css').read_text(encoding='utf-8'),
        js=(HERE / 'templates/app.js').read_text(encoding='utf-8'),
        items_json=json.dumps({'tags': items.get('tags', {}), 'list': items['list']}, ensure_ascii=False).replace('</', '<\\/'),
        by_id={i['id']: i for i in items['list']}, initial=first_syllable(d['subject']['name_te']),
        template_version=TEMPLATE_VERSION)
    if scrub:
        spec = importlib.util.spec_from_file_location('scrub', scrub); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        page = m.clean(page)
        assert not m.left(page), m.left(page)
    Path(out_path).write_text(page, encoding='utf-8')
    return len(page)


if __name__ == '__main__':
    a = sys.argv[1:]
    scrub = None
    if '--scrub' in a:
        k = a.index('--scrub'); scrub = a[k + 1]; del a[k:k + 2]
    print(a[1], build(a[0], a[1], scrub), 'bytes')
