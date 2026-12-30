{
const APP = '';  // address of the app; while it is empty the page shows no button for it
const $ = (s) => document.querySelector(s), $$ = (s) => [...document.querySelectorAll(s)], root = document.documentElement;
const keep = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch { return null; } };
const calm = matchMedia('(prefers-reduced-motion: reduce)');
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
let lang = keep('lang') === 'en' ? 'en' : 'ar', gov = clamp(Number(keep('gov')) || 0, 0, 13);
const t = (k, o = {}) => TEXT[lang][k].replace(/\{(\w+)\}/g, (_, x) => o[x]);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
const num = (n) => n.toLocaleString('en-US'), money = (n) => t('money', { n: num(n) });
const clock = (h) => { const m = Math.round(h * 60 / 15) * 15, H = Math.floor(m / 60), x = (H + 11) % 12 + 1; return `${x}:${String(m % 60).padStart(2, '0')} ${t(H < 16 ? 'noon' : 'pm')}`; };

// --- live models: drawn only when something changed, and only while on screen
const load = (src) => new Promise((ok, no) => { const s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = no; document.head.append(s); });
const linear = (hex) => [1, 3, 5].map((i) => .25 + .7 * (parseInt(hex.slice(i, i + 2), 16) / 255) ** 2.2);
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
    if (scene === undefined) { scene = null; try { await load(file); scene = Scene(canvas); box.classList.add('live'); } catch { box.classList.add('still'); } }
    ask();
  }, { rootMargin: '300px' }).observe(canvas);
  new ResizeObserver(ask).observe(canvas);
  canvas.addEventListener('webglcontextlost', () => { box.classList.remove('live'); box.classList.add('still'); });
  canvas.addEventListener('pointerdown', (e) => { spin = e.clientX; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener('pointermove', (e) => { if (!e.buttons) return; want += (e.clientX - spin) * .008; spin = e.clientX; ask(); });
  canvas.addEventListener('keydown', (e) => { const d = { ArrowLeft: -.25, ArrowRight: .25 }[e.key]; if (d) { want += d; ask(); e.preventDefault(); } });
  return { ask };
}
// Moves a number towards its goal and redraws on the way.
const slide = (ms, set) => { let id = 0, now = 0; return (to) => { cancelAnimationFrame(id); if (calm.matches) { now = to; set(to); return; } const from = now, t0 = performance.now(); const go = (n) => { const k = clamp((n - t0) / ms); now = from + (to - from) * k * k * (3 - 2 * k); set(now); if (k < 1) id = requestAnimationFrame(go); }; id = requestAnimationFrame(go); }; };

// --- the tray and its evening
const OPEN = 14, SHUT = 23, STEPS = [[14, 35], [18, 23], [20, 14], [22, 0]], N = Things.pieces;
const taken = [[14, 0], [18, .2], [20, .5], [22, .8], [22.75, 1], [23, 1]];
let hour = OPEN, playing = 0, touched = false;
const share = (h) => { for (let i = 1; i < taken.length; i++) if (h <= taken[i][0]) { const [a, x] = taken[i - 1], [b, y] = taken[i]; return x + (y - x) * (h - a) / (b - a); } return 1; };
const trayView = () => ({ items: Things.tray(share(hour)), pitch: .74, fit: [1.42, 1.18], look: [0, .1, 0], bounce: linear(GOVS[gov][3]) });
const tray = stage($('#tray'), 'models/tray.js', trayView);
const range = $('#hour');
function evening() {
  let s = 0; STEPS.forEach(([h], i) => { if (hour >= h) s = i; });
  const left = N - Math.floor(share(hour) * N + 1e-6), over = left <= 0, k = (hour - OPEN) / (SHUT - OPEN);
  $('#price').textContent = STEPS[s][1] ? money(STEPS[s][1]) : t('free');
  $('#old').textContent = s ? money(35) : ''; $('#old').hidden = !s;
  $('#stage').textContent = t('s' + (over ? 4 : s));
  $('#left').textContent = over ? t('empty') : t(left === 1 ? 'leftOne' : left === 2 ? 'leftTwo' : left <= 10 ? 'leftFew' : 'left', { n: left });
  $('#now').textContent = t('time', { t: clock(hour) });
  range.value = hour; range.setAttribute('aria-valuetext', `${clock(hour)}, ${$('#price').textContent}`);
  range.style.setProperty('--k', k); root.style.setProperty('--night', `${Math.round(k * 46)}%`);
  $$('#marks li').forEach((li, i) => li.classList.toggle('on', i === s));
  tray.ask();
}
range.addEventListener('input', () => { touched = true; cancelAnimationFrame(playing); hour = Number(range.value); evening(); });
$('#marks').addEventListener('click', (e) => { const li = e.target.closest('li'); if (!li) return; touched = true; cancelAnimationFrame(playing); const to = Number(li.dataset.h) + .01, from = hour, t0 = performance.now(); const go = (n) => { const k = calm.matches ? 1 : clamp((n - t0) / 900); hour = from + (to - from) * k; evening(); if (k < 1) playing = requestAnimationFrame(go); }; go(t0); });
function play() {  // once, by itself, until somebody touches the time
  if (calm.matches || touched) { if (calm.matches) { hour = 20.5; evening(); } return; }
  const t0 = performance.now(), ms = 9000;
  const go = (n) => { if (touched) return; const k = clamp((n - t0) / ms); hour = OPEN + (20.6 - OPEN) * (k < .5 ? 2 * k * k : 1 - 2 * (1 - k) ** 2); evening(); if (k < 1) playing = requestAnimationFrame(go); };
  playing = requestAnimationFrame(go);
}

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
const breadView = () => ({ items: Things.bread(torn), pitch: .8, fit: [1.62, 1.12], look: [0, .06, 0], bounce: linear(GOVS[gov][5]) });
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
const boxView = () => batch === 3 ? { items: Things.sack(), pitch: .32, fit: [.85, .82], look: [0, .4, 0], reach: 1.3, bounce: linear(GOVS[gov][3]) } : { items: Things.carton(lid, TINT[batch]), pitch: .52, fit: [1.4, 1.12], look: [0, .36, 0], bounce: linear(GOVS[gov][3]) };
boxView.yaw = .55;
const goods = stage($('#goods'), 'models/factory.js', boxView), lidTo = slide(800, (x) => { lid = x; goods.ask(); });
function factory() {
  const all = TEXT[lang].factories;
  $('#cases').replaceChildren(...all.map((f, i) => { const b = el('button', '', f.k); b.type = 'button'; b.setAttribute('aria-pressed', i === batch); b.onclick = () => { batch = i; lidTo(i === 4 ? 0 : 1); factory(); goods.ask(); }; return b; }));
  $('#route').dataset.to = ['people', 'people', 'people', 'feed', 'no'][batch]; $('#routeH').textContent = all[batch].h; $('#routeP').textContent = all[batch].p;
}

// --- governorates and languages
function paint() {
  const [slug, ar, en, a, night, b] = GOVS[gov]; root.style.setProperty('--a', a); root.style.setProperty('--n', night); root.style.setProperty('--b', b); root.style.setProperty('--motif', `url(img/motif_${slug}.png)`);
  $('meta[name=theme-color]').content = a; $('#place').value = gov;
  $$('#govs button').forEach((x, i) => x.setAttribute('aria-pressed', i === gov)); tray.ask(); bread.ask(); goods.ask();
}
const choose = (i) => { gov = i; keep('gov', i); paint(); };
function speak() {
  root.lang = lang; root.dir = lang === 'ar' ? 'rtl' : 'ltr'; document.title = t('title');
  $$('[data-t]').forEach((e) => { e.textContent = t(e.dataset.t); }); $$('[data-label]').forEach((e) => e.setAttribute('aria-label', t(e.dataset.label)));
  $('#lang').lang = lang === 'ar' ? 'en' : 'ar';
  $('#marks').replaceChildren(...STEPS.map(([h, price]) => { const li = el('li'); li.dataset.h = h; li.style.setProperty('--at', (h - OPEN) / (SHUT - OPEN)); li.append(el('b', '', price ? money(price) : t('free')), el('span', '', clock(h).split(' ')[0])); return li; }));
  $('#place').replaceChildren(...GOVS.map((g, i) => { const o = el('option', '', g[lang === 'ar' ? 1 : 2]); o.value = i; return o; }));
  $('#govs').replaceChildren(...GOVS.map((g, i) => { const b = el('button'); b.type = 'button'; b.style.cssText = `--a:${g[3]};--b:${g[5]};--motif:url(img/motif_${g[0]}.png)`; b.append(el('b', '', g[lang === 'ar' ? 1 : 2]), el('span', '', g[lang === 'ar' ? 6 : 7])); b.onclick = () => choose(i); return b; }));
  $('#shoplist').replaceChildren(...TEXT[lang].shop.map((s) => { const li = el('li'); li.append(el('h3', '', s.h), el('p', '', s.p)); return li; }));
  $('#trust').textContent = t('deals', { d: 48, p: 31 });
  paint(); evening(); offers(); hand(); factory();
}
$('#lang').onclick = () => { const y = scrollY, at = $$('main > section').find((s) => s.getBoundingClientRect().bottom > 80), top = at?.getBoundingClientRect().top; lang = lang === 'ar' ? 'en' : 'ar'; keep('lang', lang); speak(); if (y > 4 && at) scrollBy({ top: at.getBoundingClientRect().top - top, behavior: 'instant' }); };
$('#place').onchange = (e) => choose(Number(e.target.value));
if (APP) { $('#open').href = APP; $('#open').hidden = false; }
speak(); lidTo(1); play();
}
