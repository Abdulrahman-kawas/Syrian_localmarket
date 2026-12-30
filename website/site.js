{
const APP = '';  // address of the app; while it is empty the page shows no button for it
const $ = (s) => document.querySelector(s), $$ = (s) => [...document.querySelectorAll(s)], root = document.documentElement;
const keep = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch { return null; } };
const calm = matchMedia('(prefers-reduced-motion: reduce)');
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
let lang = keep('lang') === 'en' ? 'en' : 'ar';
const t = (k, o = {}) => TEXT[lang][k].replace(/\{(\w+)\}/g, (_, x) => o[x]);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
const num = (n) => n.toLocaleString('en-US'), money = (n) => t('money', { n: num(n) });
const clock = (h) => { const m = Math.round(h * 60 / 15) * 15, H = Math.floor(m / 60), x = (H + 11) % 12 + 1; return `${x}:${String(m % 60).padStart(2, '0')} ${t(H < 16 ? 'noon' : 'pm')}`; };

// --- live models: drawn only when something changed, and only while on screen
const files = {}, need = (src) => files[src] ??= load(src).then(() => { files[src].ok = true; });
const load = (src) => new Promise((ok, no) => { const s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = no; document.head.append(s); });
const linear = (hex) => [1, 3, 5].map((i) => .25 + .7 * (parseInt(hex.slice(i, i + 2), 16) / 255) ** 2.2);
const ground = () => linear(isNight() ? '#1E6B56' : '#CFEBD8');  // the wall throws its colour back on the food
function stage(canvas, file, view) {
  let scene, yaw = 0, want = 0, asked = false, seen = false, spin = 0;
  const box = canvas.parentElement;
  const draw = () => {
    asked = false; if (!scene || !seen) return;
    yaw += (want - yaw) * .18; if (Math.abs(want - yaw) > .002) ask();
    scene.draw({ ...view(yaw), yaw: (view.yaw ?? 0) + yaw });
  };
  const ask = () => { if (!asked) { asked = true; requestAnimationFrame(draw); } };
  new IntersectionObserver(async ([e]) => {
    seen = e.isIntersecting; if (!seen) return;
    if (scene === undefined) { scene = null; try { await need(file); scene = Scene(canvas); box.classList.add('live'); } catch { box.classList.add('still'); } }
    ask();
  }, { rootMargin: '300px' }).observe(canvas);
  new ResizeObserver(ask).observe(canvas);
  canvas.addEventListener('webglcontextlost', () => { box.classList.remove('live'); box.classList.add('still'); });
  canvas.addEventListener('pointerdown', (e) => { spin = e.clientX; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener('pointermove', (e) => { if (!e.buttons) return; want += (e.clientX - spin) * .008; spin = e.clientX; ask(); });
  canvas.addEventListener('keydown', (e) => { const d = { ArrowLeft: -.25, ArrowRight: .25 }[e.key]; if (d) { want += d; ask(); e.preventDefault(); } });
  return { ask, seen: () => seen };
}
// Moves a number towards its goal and redraws on the way.
const slide = (ms, set) => { let id = 0, now = 0; return (to) => { cancelAnimationFrame(id); if (calm.matches) { now = to; set(to); return; } const from = now, t0 = performance.now(); const go = (n) => { const k = clamp((n - t0) / ms); now = from + (to - from) * k * k * (3 - 2 * k); set(now); if (k < 1) id = requestAnimationFrame(go); }; id = requestAnimationFrame(go); }; };

// --- the food at the top and its last days
const VIEW = {  // how each food is looked at; the last one is the sheep
  sweets: [() => Things.tray(0), .7, [1.56, 1.36], [0, .28, 0], 0], cans: [() => Things.cans(), .36, [1.02, .78], [0, .42, 0], 0], wrap: [() => Things.wrap(), .55, [1.18, .9], [0, .36, 0], 0], bread: [() => Things.bread(0), .76, [1.6, 1.4], [0, .32, 0], 0],
  sheep: [null, .2, [1.62, .9], [.44, .52, 0], -.32] };
const SHEEP = 'models/animals.js', mixed = (a, b, k) => a.map((x, i) => x + (b[i] - x) * k), { size, chain, move } = M3;
let food = 0, day = 0, shown = 'sweets', away = 0, hop = 0, low = 0, playing = 0, touched = false;
const at = () => FOODS[food].stops[day], last = () => at()[2] === 'animals';
const trayView = () => {
  const v = VIEW[shown], w = VIEW.sheep, k = away, items = [], put = (list, m) => { for (const it of list) items.push({ ...it, at: chain(m, it.at) }); };
  if (k < 1) { const s = Math.max(.001, 1 - k * 1.25), up = Math.sin(hop * Math.PI) * .16; if (s > .001) put(v[0](), chain(move(k * 1.1, up + k * .1, 0), size(s))); }
  if (k > 0 && files[SHEEP]?.ok) put(Things.sheep(low * (.9 + .1 * Math.cos(low * 40)), k), size(Math.min(1, .55 + k * .45)));
  return { items, pitch: v[1] + (w[1] - v[1]) * k, fit: mixed(v[2], w[2], k), look: mixed(v[3], w[3], k), bounce: ground(), reach: 1.7 + .5 * k };
};
trayView.yaw = 0;
const tray = stage($('#tray'), 'models/tray.js', trayView);
const leave = slide(900, (x) => { away = x; trayView.yaw = VIEW.sheep[4] * x; tray.ask(); }), jump = slide(520, (x) => { hop = x % 1; tray.ask(); }), graze = slide(2600, (x) => { low = x; tray.ask(); });
const priceOf = ([, , how, price]) => how === 'free' || how === 'animals' ? t('free') : money(price);
const SIDES = ['mujaddara', 'sweets', 'bread', 'tomatoes']; // the picture in each arch of "the idea"
const say = (group, how, n) => TEXT[lang][group][how].replace('{n}', n);
const cut = (now, old) => Math.round((1 - now / old) * 100);
let hops = 0;
const wall = Glass($('#wall'), { arch: () => $('.tray'), quiet: () => [$('.hero .words'), $('.deal'), $('.clock')] }), sunTo = slide(1100, (x) => wall?.evening(x));
Glass($('#wall2'), { always: 'deep', quiet: () => [$('#hand .words'), $('.desk')] }); Glass($('#wall3'), { always: 'deep' });
function evening() {
  const f = FOODS[food], [, , how, price] = at(), n = f.stops.length;
  $('#fname').textContent = f[lang]; $('#now').textContent = at()[lang === 'ar' ? 0 : 1];
  $('#price').textContent = how === 'animals' ? say('how', 'animals') : priceOf(at()); $('#price').classList.toggle('word', how === 'animals');
  $('#old').textContent = price < f.old ? money(f.old) : ''; $('#old').hidden = price >= f.old || how === 'animals';
  $('#stage').textContent = how === 'animals' || how === 'free' ? '' : say('how', how, cut(price, f.old)); $('#then').textContent = say('then', how);
  range.max = n - 1; range.value = day; range.setAttribute('aria-valuetext', `${$('#now').textContent}: ${$('#price').textContent}`);
  range.style.setProperty('--k', day / (n - 1)); sunTo(how === 'animals' ? 0 : how === 'free' ? 1 : day / (n - 1));
  $('#marks').replaceChildren(...f.stops.map((x, i) => { const li = el('li', i === day ? 'on' : ''); li.dataset.i = i; li.style.setProperty('--at', i / (n - 1)); li.append(el('b', '', x[lang === 'ar' ? 0 : 1]), el('span', '', x[2] === 'animals' ? say('how', 'animals') : priceOf(x))); return li; }));
  $$('#foods button').forEach((b, i) => b.setAttribute('aria-pressed', i === food)); $('#still').src = `img/food_${last() ? 'sheep' : f.img}.webp`;
}
const range = $('#hour');
async function goTo(i) {
  day = clamp(i, 0, FOODS[food].stops.length - 1); evening();
  if (last()) { await need(SHEEP).catch(() => {}); if (last()) { leave(1); graze(1); } } else { leave(0); graze(0); jump(++hops); }
}
async function serve(i) {
  food = i; day = 0; evening(); const f = FOODS[i]; await need(`models/${f.model}.js`).catch(() => {}); if (food !== i) return;
  shown = f.img; leave(0); graze(0); jump(++hops);
}
const hands = () => { touched = true; clearTimeout(playing); };
range.addEventListener('input', () => { hands(); goTo(Number(range.value)); });
$('#marks').addEventListener('click', (e) => { const li = e.target.closest('li'); if (li) { hands(); goTo(Number(li.dataset.i)); } });
function play() {  // once, by itself, until somebody touches something
  if (calm.matches) return;
  const next = () => { playing = setTimeout(() => { if (touched) return; if (!tray.seen()) return next(); if (day < FOODS[food].stops.length - 1) { goTo(day + 1); next(); } }, 1900); };
  next();
}

// --- "I have food": what, from which day to which day, how
let mine = 0, from = 0, to = 2, way = 'off';
const dayName = (i) => { if (i < 2) return t(i ? 'tomorrow' : 'today'); return new Intl.DateTimeFormat(lang === 'ar' ? 'ar-SY-u-nu-latn' : 'en-GB', { weekday: 'long', timeZone: 'Asia/Damascus' }).format(Date.now() + i * 864e5); };
const pressed = (b, on) => { b.type = 'button'; b.setAttribute('aria-pressed', on); return b; };
function maker(focus) {
  const h = HAVE[mine]; if (h[5] && way === 'animals') way = 'off';
  $('#have').replaceChildren(...HAVE.map((x, i) => { const b = pressed(el('button'), i === mine), im = el('img'); im.src = `img/food_${x[0]}.webp`; im.alt = ''; im.width = im.height = 88; b.append(im, el('span', '', x[lang === 'ar' ? 1 : 2])); b.onclick = () => { mine = i; maker('#have'); }; return b; }));
  $('#days').replaceChildren(...Array.from({ length: 8 }, (_, i) => { const b = pressed(el('button', i >= from && i <= to ? 'in' : '', dayName(i)), i === from || i === to); b.onclick = () => { if (from === to && i > from) to = i; else from = to = i; maker('#days'); }; return b; }));
  $('#ways').replaceChildren(...['off', 'cost', 'free', 'animals'].map((w) => { const b = pressed(el('button', '', w === 'off' ? say('how', 'off', '').replace(/ ?%/, '').trim() : say('how', w)), w === way); b.dataset.w = w; b.disabled = w === 'animals' && !!h[5]; b.onclick = () => { way = w; maker('#ways'); }; return b; }));
  if (lang === 'en') $('#ways button').textContent = 'Reduced';
  $('#why').textContent = h[5] ? t('noMeat') : '';
  const n = to - from, falls = way === 'off' && n > 0, start = way === 'off' ? Math.round(h[3] * .8 / 5) * 5 : way === 'cost' ? h[4] : 0, paid = way === 'off' || way === 'cost';
  $('#oImg').src = `img/food_${h[0]}.webp`; $('#oName').textContent = h[lang === 'ar' ? 1 : 2];
  $('#oDays').textContent = n ? t('range', { a: dayName(from), b: dayName(to) }) : t('oneDay', { a: dayName(from) });
  $('#oPrice').textContent = paid ? money(start) : say('how', way); $('#oOld').textContent = paid ? money(h[3]) : ''; $('#oOff').textContent = paid ? `-${cut(start, h[3])}%` : '';
  $('#oDown').hidden = !falls; const list = falls && $('#down').checked;
  $('#oSteps').hidden = !list; $('#oSteps').replaceChildren(...(list ? Array.from({ length: n + 1 }, (_, i) => { const p = Math.round((start + (h[4] - start) * i / n) / 5) * 5, li = el('li'); li.append(el('span', '', dayName(from + i)), el('b', '', money(p))); return li; }) : []));
  $('#oNote').textContent = list ? t('onlyYou') : way === 'animals' ? t('notPeople') : say('then', way);
  if (focus) $(`${focus} [aria-pressed=true]`)?.focus({ preventScroll: true });
}
$('#down').onchange = () => maker();

// --- the collector's round
const STOPS = [[60, 212, 'bread'], [140, 92, 'bread'], [236, 176, 'tomatoes'], [318, 70, 'cans'], [392, 196, 'mujaddara'], [468, 88, 'bread'], [552, 214, 'sheep']], S = 'http://www.w3.org/2000/svg';
let trip = 0, nib = 0;
const flockView = () => ({ items: Things.sheep(nib * (.9 + .1 * Math.cos(nib * 40)), clamp(trip * 1.15 - .05)), pitch: .2, fit: [1.62, .98], look: [.44, .46, 0], bounce: ground(), reach: 2.2 });
flockView.yaw = -.32;
const flock = stage($('#sheep'), SHEEP, flockView), nibble = slide(2600, (x) => { nib = x; flock.ask(); });
const svg = (tag, set, ...kids) => { const e = document.createElementNS(S, tag); for (const k in set) e.setAttribute(k, set[k]); e.append(...kids); return e; };
const way0 = STOPS.reduce((d, [x, y], i) => i ? `${d} C ${(STOPS[i - 1][0] + x) / 2} ${STOPS[i - 1][1]}, ${(STOPS[i - 1][0] + x) / 2} ${y}, ${x} ${y}` : `M ${x} ${y}`, '');
function drawMap() {
  $('#map').replaceChildren(svg('path', { d: way0, class: 'road' }), svg('path', { d: way0, class: 'went', pathLength: 1 }), ...STOPS.map(([x, y, img], i) => { const g = svg('g', { transform: `translate(${lang === 'ar' ? 600 - x : x} ${y})` }), big = i === STOPS.length - 1 ? 38 : 32; g.append(svg('circle', { r: big }), svg('image', { href: `img/food_${img}.webp`, x: -big * .9, y: -big * .9, width: big * 1.8, height: big * 1.8 }), svg('text', { y: big + 22 }, TEXT[lang].stops[i])); return g; }));
  if (lang === 'ar') $$('#map path').forEach((p) => p.setAttribute('transform', 'translate(600 0) scale(-1 1)'));
  went();
}
function went() { $('#map .went').style.strokeDashoffset = 1 - trip; $$('#map g').forEach((g, i) => g.classList.toggle('on', trip > 0 && trip >= i / (STOPS.length - 1) - .004)); $('#round').textContent = t(trip >= 1 ? 'roundAgain' : 'round'); flock.ask(); }
const travel = slide(5200, (x) => { trip = x; went(); if (x >= 1) { nibble(1); $('#round').disabled = false; } });
$('#round').onclick = () => { trip = nib = 0; travel(0); nibble(0); went(); $('#round').disabled = !calm.matches; requestAnimationFrame(() => travel(1)); };

// --- one product, every shop
let product = 0, sort = 2;
function offers() {
  const list = $('#products'); list.replaceChildren(...PRODUCTS.map((p, i) => { const b = el('button'); b.type = 'button'; b.setAttribute('aria-pressed', i === product); const im = el('img'); im.src = `img/food_${p.img}.webp`; im.alt = ''; im.width = im.height = 120; b.append(im, el('span', '', p[lang])); b.onclick = () => { product = i; offers(); }; return b; }));
  const p = PRODUCTS[product]; $('#big').src = `img/food_${p.img}.webp`; $('#big').alt = p[lang]; $('#pname').textContent = p[lang]; $('#cold').hidden = !p.cold;
  $('#shops').replaceChildren(...[...p.shops].sort((a, b) => a[sort] - b[sort]).map(([ar, en, far, now, old, till, ok, d, n]) => {
    const li = el('li'), who = el('div'), cost = el('div', 'cost');
    const name = el('h4', '', lang === 'ar' ? ar : en), mark = el('span', ok ? 'mark ok' : 'mark', t(ok ? 'verified' : 'notYet'));
    who.append(name, mark, el('p', '', t('deals', { d: num(d), p: num(n) })));
    const facts = el('p', 'facts', `${far < 1000 ? t('m', { n: far }) : t('km', { n: (far / 1000).toFixed(1) })}، ${t('until', { t: clock(till) })}`.replace('،', lang === 'ar' ? '،' : ','));
    who.append(facts);
    const off = el('b', 'off', `-${Math.floor((1 - now / old) * 100)}%`); off.dir = 'ltr';
    cost.append(el('strong', '', money(now)), el('s', '', t('was', { n: num(old) })), off); li.append(who, cost); return li;
  }));
  $('#near').setAttribute('aria-pressed', sort === 2); $('#cheap').setAttribute('aria-pressed', sort === 3);
}
$('#near').onclick = () => { sort = 2; offers(); }; $('#cheap').onclick = () => { sort = 3; offers(); };

// --- the handover
const NUMS = ['1349', '2348', '3404', '4959', '5975', '6875', '7625', '8541', '9560']; let state = '', torn = 0;
const breadView = () => ({ items: Things.bread(torn), pitch: .8, fit: [1.62, 1.12], look: [0, .06, 0], bounce: ground() });
const bread = stage($('#bread'), 'models/bread.js', breadView), tearTo = slide(1100, (x) => { torn = x; bread.ask(); });
function hand() {
  const done = state === 'done'; $('#hand').dataset.state = state;
  $('#ask').textContent = t(done ? 'done' : state === 'wrong' ? 'wrong' : 'ask');
  $('#tiles').hidden = done; $('#record').hidden = !done;
}
$('#tiles').replaceChildren(...NUMS.map((n, i) => { const b = el('button'); b.type = 'button'; const im = el('img'); im.src = `img/pic_${i + 1}.webp`; im.alt = ''; im.width = im.height = 44; b.append(im, el('span', '', n)); b.onclick = () => { if (n === '9560') { state = 'done'; tearTo(1); hand(); $('#again').focus({ preventScroll: true }); const r = $('#bread').getBoundingClientRect(); if (r.top < 0) scrollBy({ top: r.top - 90, behavior: calm.matches ? 'instant' : 'smooth' }); } else { state = 'wrong'; hand(); b.classList.remove('no'); void b.offsetWidth; b.classList.add('no'); } }; return b; }));
$('#again').onclick = () => { state = ''; tearTo(0); hand(); };

// --- factories
let batch = 0, lid = 0, lidGoal = 0;
const TINT = [[1, 1, 1], [1, 1, 1], [.78, .72, .7], [1, 1, 1], [.62, .66, .55]];
const boxView = () => batch === 3 ? { items: Things.sack(), pitch: .32, fit: [.85, .82], look: [0, .4, 0], reach: 1.3, bounce: ground() } : { items: Things.carton(lid, TINT[batch]), pitch: .52, fit: [1.4, 1.12], look: [0, .36, 0], bounce: ground() };
boxView.yaw = .55;
const goods = stage($('#goods'), 'models/factory.js', boxView), lidTo = slide(800, (x) => { lid = x; goods.ask(); });
function factory() {
  const all = TEXT[lang].factories;
  $('#cases').replaceChildren(...all.map((f, i) => { const b = el('button', '', f.k); b.type = 'button'; b.setAttribute('aria-pressed', i === batch); b.onclick = () => { batch = i; lidTo(i === 4 ? 0 : 1); factory(); goods.ask(); }; return b; }));
  $('#route').dataset.to = ['people', 'people', 'people', 'feed', 'no'][batch]; $('#routeH').textContent = all[batch].h; $('#routeP').textContent = all[batch].p;
}

// --- governorates and languages
function speak() {
  root.lang = lang; root.dir = lang === 'ar' ? 'rtl' : 'ltr'; document.title = t('title');
  $$('[data-t]').forEach((e) => { e.textContent = t(e.dataset.t); }); $$('[data-label]').forEach((e) => e.setAttribute('aria-label', t(e.dataset.label)));
  $('#lang').lang = lang === 'ar' ? 'en' : 'ar';
  $('#foods').replaceChildren(...FOODS.map((f, i) => { const b = el('button', '', f[lang]); b.type = 'button'; b.onclick = () => { hands(); serve(i); }; return b; }));
  $('#aniList').replaceChildren(...TEXT[lang].ani.map((x) => el('li', '', x)));
  $('#govs').replaceChildren(...GOVS.map((g, i) => { const b = el('a', 'lit lean'); b.href = 'offers.html'; b.style.cssText = `--i:${i};--g:${g[3]};--gl:${g[4]};--motif:url(img/motif_${g[0]}.png)`; b.append(el('b', '', g[lang === 'ar' ? 1 : 2]), el('span', '', g[lang === 'ar' ? 6 : 7])); b.onclick = () => { keep('gov', i); keep('offers.all', 'no'); }; return b; }));
  $('#sides').replaceChildren(...TEXT[lang].why.map((s, i) => { const li = el('li', 'lit'), arch = el('div', 'arch'), pic = el('img'); arch.append(el('i')); Object.assign(pic, { src: `img/food_${SIDES[i]}.webp`, alt: '', width: 480, height: 480, loading: 'lazy' }); li.append(arch, pic, el('h3', '', s.h), el('p', '', s.p)); return li; }));
  $('#shoplist').replaceChildren(...TEXT[lang].keep.map((s) => { const li = el('li'); li.append(el('h3', '', s.h), el('p', '', s.p)); return li; }));
  $('#trust').textContent = t('deals', { d: 48, p: 31 });
  showMode(); evening(); maker(); drawMap(); offers(); hand(); factory();
}
$('#lang').onclick = () => { const y = scrollY, at = $$('main > section').find((s) => s.getBoundingClientRect().bottom > 80), top = at?.getBoundingClientRect().top; lang = lang === 'ar' ? 'en' : 'ar'; keep('lang', lang); speak(); if (y > 4 && at) scrollBy({ top: at.getBoundingClientRect().top - top, behavior: 'instant' }); };
if (APP) { $('#open').href = APP; $('#open').hidden = false; }
speak(); lidTo(1); play();
new IntersectionObserver(([e]) => $('#govs').classList.toggle('seen', e.isIntersecting)).observe($('#govs'));
addEventListener('theme', () => { for (const x of [tray, bread, goods, flock]) x.ask(); });
addEventListener('load', () => setTimeout(() => need(SHEEP).catch(() => {}), 1500));
}
