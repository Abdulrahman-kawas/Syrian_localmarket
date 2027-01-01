{
// In detail: the handover, the way of the feed, the goods of a factory.
const $ = (s) => document.querySelector(s), $$ = (s) => [...document.querySelectorAll(s)], root = document.documentElement;
const keep = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch { return null; } };
const calm = matchMedia('(prefers-reduced-motion: reduce)'), clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
let lang = keep('lang') === 'en' ? 'en' : 'ar';
const t = (k, o = {}) => TEXT[lang][k].replace(/\{(\w+)\}/g, (_, x) => o[x]);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
// Moves a number towards its goal and redraws on the way.
const slide = (ms, set) => { let id = 0, now = 0; return (to) => { cancelAnimationFrame(id); if (calm.matches) { now = to; set(to); return; } const from = now, t0 = performance.now(); const go = (n) => { const k = clamp((n - t0) / ms); now = from + (to - from) * k * k * (3 - 2 * k); set(now); if (k < 1) id = requestAnimationFrame(go); }; id = requestAnimationFrame(go); }; };

// --- the way of the feed: much of it in one place, so the trip is worth it
const STOPS = [[72, 196, 'rice'], [222, 74, 'bread'], [376, 190, 'tomatoes'], [534, 84, 'sheep']], S = 'http://www.w3.org/2000/svg';
let trip = 0;
const svg = (tag, set, ...kids) => { const e = document.createElementNS(S, tag); for (const k in set) e.setAttribute(k, set[k]); e.append(...kids); return e; };
const way0 = STOPS.reduce((d, [x, y], i) => i ? `${d} C ${(STOPS[i - 1][0] + x) / 2} ${STOPS[i - 1][1]}, ${(STOPS[i - 1][0] + x) / 2} ${y}, ${x} ${y}` : `M ${x} ${y}`, '');
function drawMap() {
  $('#map').replaceChildren(svg('path', { d: way0, class: 'road' }), svg('path', { d: way0, class: 'went', pathLength: 1 }), ...STOPS.map(([x, y, img], i) => { const g = svg('g', { transform: `translate(${lang === 'ar' ? 600 - x : x} ${y})` }), big = i === STOPS.length - 1 ? 52 : 44, [name, much] = TEXT[lang].stops[i]; g.append(svg('circle', { r: big }), svg('image', { href: `photo/${img}_s.webp`, x: -big, y: -big, width: big * 2, height: big * 2 }), svg('text', { y: big + 24 }, name), svg('text', { y: big + 48, class: 'much' }, much)); return g; }));
  if (lang === 'ar') $$('#map path').forEach((p) => p.setAttribute('transform', 'translate(600 0) scale(-1 1)'));
  went();
}
function went() { $('#map .went').style.strokeDashoffset = 1 - trip; $$('#map g').forEach((g, i) => g.classList.toggle('on', trip > 0 && trip >= i / (STOPS.length - 1) - .004)); $('#round').textContent = t(trip >= 1 ? 'roundAgain' : 'round'); }
const travel = slide(5200, (x) => { trip = x; went(); if (x >= 1) $('#round').disabled = false; });
$('#round').onclick = () => { trip = 0; travel(0); went(); $('#round').disabled = !calm.matches; requestAnimationFrame(() => travel(1)); };

// --- the handover: a short film on two phones, the buyer's and the seller's, always the same moment on both. It plays while it is in sight; whoever asked for less motion sees the end of each scene instead
const NUMS = ['1349', '2348', '3404', '4959', '5975', '6875', '7625', '8541', '9560'], RIGHT = 8, SAMPLE = 'LAMMA-SAMPLE-9560', WHO = ['buyer', 'seller'];
let scene = 0, take = 0, playing = true, inSight = false, code = '';
const kid = (tag, cls, ...kids) => { const e = el(tag, cls); e.append(...kids.filter(Boolean)); return e; }, say = (k) => el('p', 'say', t(k)), photo = (name) => { const im = el('img', 'food'); im.src = `photo/${name}_s.webp`; im.alt = ''; return im; };
const pic = (i, size) => { const im = el('img'); im.src = `img/pic_${i + 1}.webp`; im.alt = ''; im.width = im.height = size; return im; }, square = () => { const im = el('img', 'code'); im.alt = ''; im.width = im.height = 120; if (code) im.src = code; return im; };
import('./vendor/qrcode.mjs').then(({ default: make }) => { const q = make(3, 'M'); q.addData(SAMPLE, 'Alphanumeric'); q.make(); code = q.createDataURL(5, 10); for (const im of $$('#hand .code')) im.src = code; }).catch(() => {});
const number = () => { const n = el('b', 'big', NUMS[RIGHT]); n.dir = 'ltr'; return kid('div', 'live', pic(RIGHT, 64), n, el('i')); };
const paper = () => kid('div', 'paper', el('b', 'ok', '✓'), el('strong', '', t('done')), kid('dl', '', ...[['from', t('shopName')], ['to', t('person')], ['thing', t('sweet')], ['paidBy', t('cash')], ['recordNo', 'HL-7W0X-118']].map(([k, v]) => { const d = el('dd', '', v); if (k === 'recordNo') d.dir = 'ltr'; return kid('div', '', el('dt', '', t(k)), d); })));
const draw = (buyer, seller) => WHO.forEach((who, i) => $(`#${who}`).replaceChildren(...[buyer, seller][i]));
const mark = (who) => $(`#${who} .say`).replaceWith(kid('p', 'say ok', el('b', '', '✓'), ` ${t('done')}`));

// A finger comes up to what is pressed
function tap(target) {
  const at = $(target), home = at.closest('.screen'), a = at.getBoundingClientRect(), b = home.getBoundingClientRect(), finger = el('i', 'finger');
  finger.style.left = `${a.left + a.width / 2 - b.left - home.clientLeft}px`; finger.style.top = `${a.top + a.height / 2 - b.top - home.clientTop}px`; home.append(finger); return at;
}
// Somebody writes: the other phone says so, then the message stands on both
async function tell(by, key, rest) {
  const line = $(`#${by === 'buyer' ? 'seller' : 'buyer'} .typing`); line.textContent = t('typing'); await rest(1300); line.textContent = '';
  for (const who of WHO) $(`#${who} .talks`).append(el('p', who === by ? 'me' : '', t(key)));
}
const SCENES = [
  async (rest) => {
    draw([photo('sweets'), el('strong', '', t('sweet')), el('b', 'price', t('price')), el('p', 'btn', t('reserve'))], [say('myOffers'), photo('sweets'), el('strong', '', t('sweet')), el('p', 'soft', t('upNow'))]);
    await rest(1500); const b = tap('#buyer .btn'); await rest(700); b.classList.add('down'); await rest(350); b.textContent = t('reserved'); $('#seller .soft').replaceWith(el('p', 'btn', t('newOne'))); await rest(2200);
  },
  async (rest) => {
    draw([say('untilSix'), el('div', 'talks'), el('p', 'typing')], [say('nameSix'), el('div', 'talks'), el('p', 'typing')]);
    await rest(700); await tell('buyer', 'chat1', rest); await rest(1100); await tell('seller', 'chat2', rest); await rest(1400); await tell('buyer', 'chat3', rest); await rest(1900);
  },
  async (rest) => {
    draw([say('showNum'), number()], [say('pressNum'), kid('div', 'tiles', ...NUMS.map((n, i) => kid('p', '', pic(i, 30), el('span', '', n))))]);
    await rest(2600); const b = tap('#seller .tiles p:last-child'); await rest(700); b.classList.add('down'); await rest(400); WHO.forEach(mark); await rest(2200);
  },
  async (rest) => {
    draw([say('showCode'), kid('div', 'white', square())], [say('scanIt'), kid('div', 'lens', square())]);
    await rest(1100); $('#seller .lens').classList.add('sees'); await rest(1900); $('#buyer .white').classList.add('seen'); WHO.forEach(mark); await rest(2200);
  },
  async (rest) => { draw([paper()], [paper()]); await rest(5200); },
];
const STOP = Symbol('stop');
async function film(from) {
  const mine = ++take; const rest = async (ms) => { if (calm.matches) return; while (ms > 0) { await new Promise((ok) => { setTimeout(ok, 50); }); if (mine !== take) throw STOP; if (playing && inSight && !document.hidden) ms -= 50; } };
  try {
    for (scene = from; ; scene = (scene + 1) % SCENES.length) {
      WHO.forEach((who) => { const box = $(`#${who}`); box.className = `s${scene}`; $('.finger', box.parentElement)?.remove(); });
      $('#ask').textContent = TEXT[lang].says[scene]; $$('#moves button').forEach((b, i) => b.setAttribute('aria-pressed', i === scene));
      await SCENES[scene](rest); if (calm.matches) return;
    }
  } catch (e) { if (e !== STOP) throw e; }
}
const sign = () => { $('#play').setAttribute('aria-label', t(playing ? 'pause' : 'play')); $('#play path').setAttribute('d', playing ? 'M8 6v12M16 6v12' : 'M9 6l9 6-9 6z'); };
function hand() {
  $('#moves').replaceChildren(...TEXT[lang].moves.map((m, i) => { const b = el('button', '', m); b.type = 'button'; b.onclick = () => film(i); return b; }));
  $('#told').replaceChildren(...TEXT[lang].says.map((x) => el('li', '', x))); sign(); $('#play').hidden = calm.matches; film(scene);
}
$('#play').onclick = () => { playing = !playing; $('.phones').classList.toggle('still', !playing); sign(); };
new IntersectionObserver(([e]) => { inSight = e.isIntersecting; }, { threshold: .35 }).observe($('.phones')); calm.addEventListener('change', hand);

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
  $('#aniList').replaceChildren(...TEXT[lang].ani.map((x) => el('li', '', x)));
  $('#govs').replaceChildren(...GOVS.map((g, i) => { const a = el('a'); a.href = 'offers.html'; a.style.cssText = `--motif:url(img/motif_${g[0]}.png)`; a.append(el('i'), g[lang === 'ar' ? 1 : 2]); a.onclick = () => { keep('gov', i); keep('offers.all', 'no'); }; return a; }));
  showMode(); drawMap(); hand(); factory();
}
$('#lang').onclick = () => { lang = lang === 'ar' ? 'en' : 'ar'; keep('lang', lang); speak(); };
speak();
}
