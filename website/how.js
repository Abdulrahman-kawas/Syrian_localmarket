{
// In detail: the handover, the feed collector's round, the goods of a factory.
const $ = (s) => document.querySelector(s), $$ = (s) => [...document.querySelectorAll(s)], root = document.documentElement;
const keep = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch { return null; } };
const calm = matchMedia('(prefers-reduced-motion: reduce)'), clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
let lang = keep('lang') === 'en' ? 'en' : 'ar';
const t = (k, o = {}) => TEXT[lang][k].replace(/\{(\w+)\}/g, (_, x) => o[x]);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
// Moves a number towards its goal and redraws on the way.
const slide = (ms, set) => { let id = 0, now = 0; return (to) => { cancelAnimationFrame(id); if (calm.matches) { now = to; set(to); return; } const from = now, t0 = performance.now(); const go = (n) => { const k = clamp((n - t0) / ms); now = from + (to - from) * k * k * (3 - 2 * k); set(now); if (k < 1) id = requestAnimationFrame(go); }; id = requestAnimationFrame(go); }; };

// --- the collector's round
const STOPS = [[60, 212, 'rice'], [140, 92, 'bread'], [236, 176, 'tomatoes'], [318, 70, 'jam'], [392, 196, 'labneh'], [468, 88, 'sweets'], [552, 214, 'sheep']], S = 'http://www.w3.org/2000/svg';
let trip = 0;
const svg = (tag, set, ...kids) => { const e = document.createElementNS(S, tag); for (const k in set) e.setAttribute(k, set[k]); e.append(...kids); return e; };
const way0 = STOPS.reduce((d, [x, y], i) => i ? `${d} C ${(STOPS[i - 1][0] + x) / 2} ${STOPS[i - 1][1]}, ${(STOPS[i - 1][0] + x) / 2} ${y}, ${x} ${y}` : `M ${x} ${y}`, '');
function drawMap() {
  $('#map').replaceChildren(svg('path', { d: way0, class: 'road' }), svg('path', { d: way0, class: 'went', pathLength: 1 }), ...STOPS.map(([x, y, img], i) => { const g = svg('g', { transform: `translate(${lang === 'ar' ? 600 - x : x} ${y})` }), big = i === STOPS.length - 1 ? 38 : 32; g.append(svg('circle', { r: big }), svg('image', { href: `photo/${img}_s.webp`, x: -big, y: -big, width: big * 2, height: big * 2 }), svg('text', { y: big + 22 }, TEXT[lang].stops[i])); return g; }));
  if (lang === 'ar') $$('#map path').forEach((p) => p.setAttribute('transform', 'translate(600 0) scale(-1 1)'));
  went();
}
function went() { $('#map .went').style.strokeDashoffset = 1 - trip; $$('#map g').forEach((g, i) => g.classList.toggle('on', trip > 0 && trip >= i / (STOPS.length - 1) - .004)); $('#round').textContent = t(trip >= 1 ? 'roundAgain' : 'round'); }
const travel = slide(5200, (x) => { trip = x; went(); if (x >= 1) $('#round').disabled = false; });
$('#round').onclick = () => { trip = 0; travel(0); went(); $('#round').disabled = !calm.matches; requestAnimationFrame(() => travel(1)); };

// --- the handover
const NUMS = ['1349', '2348', '3404', '4959', '5975', '6875', '7625', '8541', '9560']; let state = '';
function hand() {
  const done = state === 'done'; $('#ask').textContent = t(done ? 'done' : state === 'wrong' ? 'wrong' : 'ask'); $('#tiles').hidden = done; $('#record').hidden = !done;
}
$('#tiles').replaceChildren(...NUMS.map((n, i) => { const b = el('button'), im = el('img'); b.type = 'button'; im.src = `img/pic_${i + 1}.webp`; im.alt = ''; im.width = im.height = 44; b.append(im, el('span', '', n)); b.onclick = () => { if (n === '9560') { state = 'done'; hand(); $('#again').focus({ preventScroll: true }); } else { state = 'wrong'; hand(); b.classList.remove('no'); void b.offsetWidth; b.classList.add('no'); } }; return b; }));
$('#again').onclick = () => { state = ''; hand(); };

// --- factories
let batch = 0;
function factory() {
  const all = TEXT[lang].factories;
  $('#cases').replaceChildren(...all.map((f, i) => { const b = el('button', '', f.k); b.type = 'button'; b.setAttribute('aria-pressed', i === batch); b.onclick = () => { batch = i; factory(); $('#cases [aria-pressed=true]').focus({ preventScroll: true }); }; return b; }));
  $('#route').dataset.to = ['people', 'people', 'people', 'feed', 'no'][batch]; $('#routeH').textContent = all[batch].h; $('#routeP').textContent = all[batch].p;
}

function speak() {
  root.lang = lang; root.dir = lang === 'ar' ? 'rtl' : 'ltr'; document.title = t('dTitle');
  $$('[data-t]').forEach((e) => { e.textContent = t(e.dataset.t); }); $$('[data-label]').forEach((e) => e.setAttribute('aria-label', t(e.dataset.label))); $('#lang').lang = lang === 'ar' ? 'en' : 'ar';
  $('#aniList').replaceChildren(...TEXT[lang].ani.map((x) => el('li', '', x))); $('#trust').textContent = t('deals', { d: 48, p: 31 });
  $('#govs').replaceChildren(...GOVS.map((g, i) => { const a = el('a'); a.href = 'offers.html'; a.style.cssText = `--motif:url(img/motif_${g[0]}.png)`; a.append(el('i'), g[lang === 'ar' ? 1 : 2]); a.onclick = () => { keep('gov', i); keep('offers.all', 'no'); }; return a; }));
  showMode(); drawMap(); hand(); factory();
}
$('#lang').onclick = () => { lang = lang === 'ar' ? 'en' : 'ar'; keep('lang', lang); speak(); };
speak();
}
