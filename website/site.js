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

// --- dates: counted from the day somebody looks, in Damascus time
const DAY = 864e5, iso = (d) => new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Damascus' }).format(d), inDays = (n) => iso(Date.now() + n * DAY);
const date = (d, year) => new Intl.DateTimeFormat(lang === 'ar' ? 'ar-SY-u-nu-latn' : 'en-GB', { day: 'numeric', month: 'long', ...(year && { year: 'numeric' }), timeZone: 'UTC' }).format(new Date(`${d}T12:00:00Z`));
// Moves a number towards its goal and redraws on the way.
const slide = (ms, set) => { let id = 0, now = 0; return (to) => { cancelAnimationFrame(id); if (calm.matches) { now = to; set(to); return; } const from = now, t0 = performance.now(); const go = (n) => { const k = clamp((n - t0) / ms); now = from + (to - from) * k * k * (3 - 2 * k); set(now); if (k < 1) id = requestAnimationFrame(go); }; id = requestAnimationFrame(go); }; };

// --- the product at the top: close to its expiry date, so its price is lower
let food = 0;
const SIDES = ['rice', 'shop', 'sharing', 'vegetables']; // the picture in each arch of "the idea"
const cut = (now, old) => Math.round((1 - now / old) * 100);
const photo = (e, name) => { const src = `photo/${name}.webp`; if (e.src.endsWith(src)) return; e.src = src; if (!calm.matches) e.animate?.([{ opacity: .35 }, { opacity: 1 }], 260); };
const framed = (name) => { const arch = el('div', 'arch'), i = el('i'), im = el('img'); Object.assign(im, { loading: 'lazy', alt: '', width: 1000, height: 750, src: `photo/${name}.webp` }); i.append(im); arch.append(i); return arch; };
Light($('#wall'), { quiet: () => [$('.hero .words'), $('.deal')] }); Light($('#wall2'), { always: 'deep', quiet: () => [$('#hand .words'), $('.desk')] }); Light($('#wall3'), { always: 'deep' });
function show() {
  const [img, ar, en, old, now, left, days] = FOODS[food];
  photo($('#shot'), img); $('#fname').textContent = lang === 'ar' ? ar : en;
  $('#price').textContent = money(now); $('#old').textContent = money(old); $('#cut').textContent = `-${cut(now, old)}%`;
  $('#exp').textContent = date(inDays(left), true); $('#span').textContent = t('range', { a: date(inDays(0)), b: date(inDays(days)) });
  $$('#foods button').forEach((b, i) => b.setAttribute('aria-pressed', i === food));
}

// --- "I have food": what, until when it is good, from which date to which date, how
const WAYS = ['off', 'cost', 'free', 'animals'], CUTS = [20, 30, 40, 50];
let mine = 0, way = 'off', was = '', less = 30, expires = '', from = '', to = '';
const pressed = (b, on) => { b.type = 'button'; b.setAttribute('aria-pressed', on); return b; }, said = (group, how) => TEXT[lang][group][how];
const fresh = (i) => { mine = i; expires = inDays(HAVE[i][5]); from = inDays(0); to = inDays(HAVE[i][5] - 1); };
function maker(focus) {
  const h = HAVE[mine], today = inDays(0), over = expires < today, meat = !!h[6]; let note = '';
  if (over) { was ||= way; way = 'animals'; } else if (was) { way = was; was = ''; }
  if (meat && way === 'animals' && !over) way = 'off';
  const people = way !== 'animals';
  if (from < today) from = today;
  if (people && to > expires) { to = expires; note = t('late', { t: date(expires) }); }
  if (people && from > expires) from = expires;
  if (to < from) to = from;
  $('#have').replaceChildren(...HAVE.map((x, i) => { const b = pressed(el('button'), i === mine), im = el('img'); im.src = `photo/${x[0]}_s.webp`; im.alt = ''; im.width = im.height = 88; b.append(im, el('span', '', x[lang === 'ar' ? 1 : 2])); b.onclick = () => { fresh(i); maker('#have'); }; return b; }));
  $('#exDate').value = expires; Object.assign($('#fromDate'), { value: from, min: today, max: people ? expires : '' }); Object.assign($('#toDate'), { value: to, min: from, max: people ? expires : '' });
  $('#late').textContent = over ? t('over') : note;
  $('#ways').replaceChildren(...WAYS.map((w) => { const b = pressed(el('button', '', said('how', w)), w === way); b.disabled = w === 'animals' ? meat : over; b.onclick = () => { way = w; maker('#ways'); }; return b; }));
  $('#cuts').hidden = way !== 'off'; $('#cuts').replaceChildren(...CUTS.map((c) => { const b = pressed(el('button', '', `-${c}%`), c === less); b.dir = 'ltr'; b.onclick = () => { less = c; maker('#cuts'); }; return b; }));
  $('#why').textContent = meat ? t('noMeat') : '';
  const now = way === 'off' ? Math.round(h[3] * (1 - less / 100) / 5) * 5 : way === 'cost' ? h[4] : 0, paid = now > 0;
  photo($('#oImg'), h[0]); $('#oName').textContent = h[lang === 'ar' ? 1 : 2];
  $('#oPrice').textContent = paid ? money(now) : said('how', way); $('#oOld').textContent = paid ? money(h[3]) : ''; $('#oOff').textContent = paid ? `-${cut(now, h[3])}%` : ''; $('#oOff').hidden = !paid;
  $('#oExp').textContent = date(expires, true); $('#oDays').textContent = from === to ? date(from) : t('range', { a: date(from), b: date(to) });
  $('#oNote').textContent = people ? said('then', way) : t('notPeople');
  if (focus) $(`${focus} [aria-pressed=true]`)?.focus({ preventScroll: true });
}
$('#exDate').onchange = (e) => { if (e.target.value) { expires = e.target.value; to = iso(Date.parse(`${expires}T12:00:00Z`) - DAY); } maker(); };
$('#fromDate').onchange = (e) => { from = e.target.value || from; maker(); };
$('#toDate').onchange = (e) => { to = e.target.value || to; maker(); };

// --- the collector's round
const STOPS = [[60, 212, 'rice'], [140, 92, 'bread'], [236, 176, 'tomatoes'], [318, 70, 'jam'], [392, 196, 'wrap'], [468, 88, 'sweets'], [552, 214, 'sheep']], S = 'http://www.w3.org/2000/svg';
let trip = 0;
const svg = (tag, set, ...kids) => { const e = document.createElementNS(S, tag); for (const k in set) e.setAttribute(k, set[k]); e.append(...kids); return e; };
const way0 = STOPS.reduce((d, [x, y], i) => i ? `${d} C ${(STOPS[i - 1][0] + x) / 2} ${STOPS[i - 1][1]}, ${(STOPS[i - 1][0] + x) / 2} ${y}, ${x} ${y}` : `M ${x} ${y}`, '');
function drawMap() {
  $('#map').replaceChildren(svg('path', { d: way0, class: 'road' }), svg('path', { d: way0, class: 'went', pathLength: 1 }), ...STOPS.map(([x, y, img], i) => { const g = svg('g', { transform: `translate(${lang === 'ar' ? 600 - x : x} ${y})` }), big = i === STOPS.length - 1 ? 38 : 32; g.append(svg('circle', { r: big }), svg('image', { href: `photo/${img}_s.webp`, x: -big, y: -big, width: big * 2, height: big * 2, 'clip-path': 'circle()' }), svg('text', { y: big + 22 }, TEXT[lang].stops[i])); return g; }));
  if (lang === 'ar') $$('#map path').forEach((p) => p.setAttribute('transform', 'translate(600 0) scale(-1 1)'));
  went();
}
function went() { $('#map .went').style.strokeDashoffset = 1 - trip; $$('#map g').forEach((g, i) => g.classList.toggle('on', trip > 0 && trip >= i / (STOPS.length - 1) - .004)); $('#round').textContent = t(trip >= 1 ? 'roundAgain' : 'round'); }
const travel = slide(5200, (x) => { trip = x; went(); if (x >= 1) $('#round').disabled = false; });
$('#round').onclick = () => { trip = 0; travel(0); went(); $('#round').disabled = !calm.matches; requestAnimationFrame(() => travel(1)); };

// --- one product, every shop
let product = 0, sort = 2;
function offers() {
  const list = $('#products'); list.replaceChildren(...PRODUCTS.map((p, i) => { const b = el('button'); b.type = 'button'; b.setAttribute('aria-pressed', i === product); const im = el('img'); im.src = `photo/${p.img}_s.webp`; im.alt = ''; im.width = im.height = 120; b.append(im, el('span', '', p[lang])); b.onclick = () => { product = i; offers(); }; return b; }));
  const p = PRODUCTS[product]; photo($('#big'), p.img); $('#big').alt = p[lang]; $('#pname').textContent = p[lang]; $('#cold').hidden = !p.cold;
  $('#shops').replaceChildren(...[...p.shops].sort((a, b) => a[sort] - b[sort]).map(([ar, en, far, now, old, till, ok, d, n]) => {
    const li = el('li'), who = el('div'), cost = el('div', 'cost');
    const name = el('h4', '', lang === 'ar' ? ar : en), mark = el('span', ok ? 'mark ok' : 'mark', t(ok ? 'verified' : 'notYet'));
    who.append(name, mark, el('p', '', t('deals', { d: num(d), p: num(n) })));
    const facts = el('p', 'facts', `${far < 1000 ? t('m', { n: far }) : t('km', { n: (far / 1000).toFixed(1) })}، ${t('until', { t: date(inDays(till)) })}`.replace('،', lang === 'ar' ? '،' : ','));
    who.append(facts);
    const off = el('b', 'off', `-${Math.floor((1 - now / old) * 100)}%`); off.dir = 'ltr';
    cost.append(el('strong', '', money(now)), el('s', '', t('was', { n: num(old) })), off); li.append(who, cost); return li;
  }));
  $('#near').setAttribute('aria-pressed', sort === 2); $('#cheap').setAttribute('aria-pressed', sort === 3);
}
$('#near').onclick = () => { sort = 2; offers(); }; $('#cheap').onclick = () => { sort = 3; offers(); };

// --- the handover
const NUMS = ['1349', '2348', '3404', '4959', '5975', '6875', '7625', '8541', '9560']; let state = '';
function hand() {
  const done = state === 'done'; $('#hand').dataset.state = state;
  $('#ask').textContent = t(done ? 'done' : state === 'wrong' ? 'wrong' : 'ask');
  $('#tiles').hidden = done; $('#record').hidden = !done;
}
$('#tiles').replaceChildren(...NUMS.map((n, i) => { const b = el('button'); b.type = 'button'; const im = el('img'); im.src = `img/pic_${i + 1}.webp`; im.alt = ''; im.width = im.height = 44; b.append(im, el('span', '', n)); b.onclick = () => { if (n === '9560') { state = 'done'; hand(); $('#again').focus({ preventScroll: true }); const r = $('.loaf').getBoundingClientRect(); if (r.top < 0) scrollBy({ top: r.top - 90, behavior: calm.matches ? 'instant' : 'smooth' }); } else { state = 'wrong'; hand(); b.classList.remove('no'); void b.offsetWidth; b.classList.add('no'); } }; return b; }));
$('#again').onclick = () => { state = ''; hand(); };

// --- factories
let batch = 0; const LOOK = ['carton', 'cans', 'carton', 'cart', 'carton'];
function factory() {
  const all = TEXT[lang].factories;
  $('#cases').replaceChildren(...all.map((f, i) => { const b = el('button', '', f.k); b.type = 'button'; b.setAttribute('aria-pressed', i === batch); b.onclick = () => { batch = i; factory(); }; return b; }));
  photo($('#goods'), LOOK[batch]); $('#goods').classList.toggle('no', batch === 4);
  $('#route').dataset.to = ['people', 'people', 'people', 'feed', 'no'][batch]; $('#routeH').textContent = all[batch].h; $('#routeP').textContent = all[batch].p;
}

// --- governorates and languages
function speak() {
  root.lang = lang; root.dir = lang === 'ar' ? 'rtl' : 'ltr'; document.title = t('title');
  $$('[data-t]').forEach((e) => { e.textContent = t(e.dataset.t); }); $$('[data-label]').forEach((e) => e.setAttribute('aria-label', t(e.dataset.label)));
  $('#lang').lang = lang === 'ar' ? 'en' : 'ar';
  $('#foods').replaceChildren(...FOODS.map((f, i) => { const b = el('button', '', f[lang === 'ar' ? 1 : 2].split(/[،,]/)[0]); b.type = 'button'; b.onclick = () => { food = i; show(); }; return b; }));
  $('#aniList').replaceChildren(...TEXT[lang].ani.map((x) => el('li', '', x)));
  $('#govs').replaceChildren(...GOVS.map((g, i) => { const b = el('a', 'lit lean'); b.href = 'offers.html'; b.style.cssText = `--i:${i};--g:${g[3]};--gl:${g[4]};--motif:url(img/motif_${g[0]}.png)`; b.append(el('b', '', g[lang === 'ar' ? 1 : 2]), el('span', '', g[lang === 'ar' ? 6 : 7])); b.onclick = () => { keep('gov', i); keep('offers.all', 'no'); }; return b; }));
  $('#sides').replaceChildren(...TEXT[lang].why.map((s, i) => { const li = el('li', 'lit'); li.append(framed(SIDES[i]), el('h3', '', s.h), el('p', '', s.p)); return li; }));
  $('#shoplist').replaceChildren(...TEXT[lang].keep.map((s) => { const li = el('li'); li.append(el('h3', '', s.h), el('p', '', s.p)); return li; }));
  $('#trust').textContent = t('deals', { d: 48, p: 31 });
  showMode(); show(); maker(); drawMap(); offers(); hand(); factory();
}
$('#lang').onclick = () => { const y = scrollY, at = $$('main > section').find((s) => s.getBoundingClientRect().bottom > 80), top = at?.getBoundingClientRect().top; lang = lang === 'ar' ? 'en' : 'ar'; keep('lang', lang); speak(); if (y > 4 && at) scrollBy({ top: at.getBoundingClientRect().top - top, behavior: 'instant' }); };
if (APP) { $('#open').href = APP; $('#open').hidden = false; }
fresh(0); speak();
}
