{
// News list shared by every page: search, topic and month filters, sort, citation links.
const D = JSON.parse(document.getElementById('page-data').textContent);
const L = D.list, TAGS = D.tags || {};
const MON = ['జనవరి','ఫిబ్రవరి','మార్చి','ఏప్రిల్','మే','జూన్','జూలై','ఆగస్టు','సెప్టెంబర్','అక్టోబర్','నవంబర్','డిసెంబర్'];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safeUrl = u => /^https:\/\//.test(u || '') ? esc(u) : '';
const day = d => { const [, m, dd] = d.split('-'); return `${+dd} ${MON[+m - 1]}`; };
const $ = id => document.getElementById(id);
const st = {q: '', tag: '', mon: 0, sort: 'date', shown: 40, open: ''};

const tagKeys = Object.keys(TAGS);
const tagCount = k => L.filter(i => (i.tags || []).includes(k)).length;
const monCount = m => L.filter(i => +i.date.slice(5, 7) === m).length;

const drawChips = () => {
  $('tags').innerHTML = tagKeys.length ? [['', 'అన్ని అంశాలు']].concat(tagKeys.map(k => [k, `${TAGS[k]} (${tagCount(k)})`]))
    .map(([k, t]) => `<button type="button" data-tag="${esc(k)}" aria-pressed="${k === st.tag}">${esc(t)}</button>`).join('') : '';
  $('months').innerHTML = [[0, 'ఏడాది మొత్తం']].concat(MON.map((m, i) => [i + 1, `${m} (${monCount(i + 1)})`]).filter(([m]) => monCount(m)))
    .map(([m, t]) => `<button type="button" data-mon="${m}" aria-pressed="${m === st.mon}">${esc(t)}</button>`).join('');
};

const pick = () => {
  const q = st.q.toLowerCase();
  let r = L.filter(i => (!st.tag || (i.tags || []).includes(st.tag)) && (!st.mon || +i.date.slice(5, 7) === st.mon)
    && (!q || (i.title + ' ' + i.text + ' ' + (i.place || '')).toLowerCase().includes(q)));
  const by = {date: (a, b) => a.date < b.date ? -1 : 1, n: (a, b) => (a.n || 1e9) - (b.n || 1e9) || (a.date < b.date ? -1 : 1),
    likes: (a, b) => b.likes - a.likes, dislikes: (a, b) => b.dislikes - a.dislikes}[st.sort];
  return r.slice().sort(by);
};

const card = i => `<details class="it" id="${esc(i.id)}"${i.id === st.open ? ' open' : ''}><summary>
<div class="meta">${i.n ? `<span class="n">${i.n}</span>` : ''}${esc(day(i.date))}${i.place ? ' · ' + esc(i.place) : ''} · ${i.likes} లైక్స్ · ${i.dislikes} డిస్‌లైక్స్ · ${i.comments} కామెంట్లు</div>
<h3>${esc(i.title)}</h3></summary><div class="body"><p>${esc(i.text)}</p>
${i.ctx ? '<p class="ctx">సందర్భం కోసం ఉంచిన వార్త; ఇందులో ఈ పేరు నేరుగా లేదు.</p>' : ''}
<div class="meta">${esc(i.id)}${(i.tags || []).length ? ' · ' + i.tags.map(t => esc(TAGS[t] || t)).join(', ') : ''}${safeUrl(i.img) ? ` · <a href="${safeUrl(i.img)}" target="_blank" rel="noopener">ఫోటో</a>` : ''}${safeUrl(i.video) ? ` · <a href="${safeUrl(i.video)}" target="_blank" rel="noopener">వీడియో</a>` : ''}</div></div></details>`;

const draw = () => {
  const r = pick();
  $('count').textContent = `${r.length} వార్తలు`;
  $('list').innerHTML = r.slice(0, st.shown).map(card).join('');
  $('more').hidden = r.length <= st.shown;
  drawChips();
};

const go = () => {
  const id = decodeURIComponent(location.hash.slice(1));
  if (!id.startsWith('LN-')) return;
  const all = L.findIndex(i => i.id === id); if (all < 0) return;
  st.open = id;
  let r = pick(), k = r.findIndex(i => i.id === id);
  if (k < 0) { st.q = ''; st.tag = ''; st.mon = 0; $('q').value = ''; r = pick(); k = r.findIndex(i => i.id === id); }
  if (k >= st.shown) st.shown = k + 1;
  draw();
  $(id)?.scrollIntoView({block: 'start'});
};

$('q').addEventListener('input', e => { st.q = e.target.value.trim(); st.shown = 40; draw(); });
$('sort').addEventListener('change', e => { st.sort = e.target.value; draw(); });
$('more').addEventListener('click', () => { st.shown += 60; draw(); });
document.addEventListener('click', e => {
  const t = e.target.closest('[data-tag]'); if (t) { st.tag = t.dataset.tag; st.shown = 40; draw(); return; }
  const m = e.target.closest('[data-mon]'); if (m) { st.mon = +m.dataset.mon; st.shown = 40; draw(); return; }
  const a = e.target.closest('a[href^="#LN-"]');
  if (a && a.getAttribute('href').slice(1) === decodeURIComponent(location.hash.slice(1))) { e.preventDefault(); go(); }
});
addEventListener('hashchange', go);
draw(); go();
}
