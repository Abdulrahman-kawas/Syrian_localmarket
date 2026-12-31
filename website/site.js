// The first page: the light behind the ornament, the offers and streets around you, and the start of your own offer.
import { get, demo, user, onSession } from './market/api.js';
import { $, $$, h, t as word, lang, setLang, keep, dark, mine, card, small, root } from './market/ui.js';
import { CODES } from './market/words.js';

const t = (k) => TEXT[lang][k], whoIs = () => { $('#who span').textContent = user()?.first_name || word(user() ? 'me' : 'enter'); };
let gov = Math.min(13, Math.max(0, Number(keep('gov')) || 0)), street = null, config = null, centres = null, near = false;

// --- the ornament stands on the same lines as the picture, so its light runs on behind the battlements
const grid = () => {
  const big = getComputedStyle($('.art.wide')).display !== 'none', a = $(big ? '.art.wide' : '.art.slim').getBoundingClientRect(), c = $('#wall').getBoundingClientRect(), k = a.height / (big ? 900 : 394), flip = big && root.dir === 'ltr';
  const x = flip ? a.right - c.left - 330 * k : a.left - c.left + (big ? 330 : 292.5) * k, edge = flip ? a.right - c.left - 770 * k : a.left - c.left + 770 * k;
  return { step: (big ? 220 : 120) * k, x, y: a.top - c.top + (big ? 520 : 204) * k, down: !big, from: big ? edge - (flip ? 0 : 60) * k : 310 * k, to: big ? edge + (flip ? -170 : 170) * k : 360 * k };
};
Light($('#wall'), { grid });

// --- four sights, one after the other. The next photograph is fetched only shortly before its turn.
const STAR = '<svg viewBox="-12 -12 24 24" aria-hidden="true"><path fill="currentColor" fill-rule="evenodd" d="M0-12L3.5-8.5H8.500V-3.500L12 0L8.500 3.500V8.500H3.500L0 12L-3.500 8.500H-8.500V3.500L-12 0L-8.500-3.500V-8.500H-3.500ZM0-3.600A3.600 3.600 0 1 0 0 3.600A3.600 3.600 0 1 0 0-3.600Z"/></svg>';
const arts = $$('.art').map((a) => $$('.sight', a)), still = matchMedia('(prefers-reduced-motion: reduce)'); let at = 0, stay = still.matches, clock = 0, seen = true;
const fetched = {}, bring = (i) => fetched[i] ??= new Promise((ok, no) => { const [first] = arts, img = $('image', first[i]), src = img.dataset.href; if (!src) return ok(); const p = new Image(); p.onload = () => { for (const a of arts) { const e = $('image', a[i]); e.setAttribute('href', src); } ok(); }; p.onerror = () => { delete fetched[i]; no(); }; p.src = src; });
function sign() {
  $('.sights').setAttribute('aria-label', t('sightNames')[at]);
  $('.which').replaceChildren(h('div', null, h('b', null, t('sightNames')[at]), t('sightNames').map((n, i) => { const b = h('button.quiet', { type: 'button', 'aria-label': n, title: n, 'aria-pressed': String(i === at), onclick: () => { stay = true; clearTimeout(clock); show(i).then(() => $$('.which button')[i].focus({ preventScroll: true })); } }); b.innerHTML = STAR; return b; })));
}
async function show(i) { try { await bring(i); } catch { return; } at = i; for (const a of arts) a.forEach((g, k) => g.classList.toggle('on', k === i)); sign(); next(); }
function next() { clearTimeout(clock); if (stay || !seen || document.hidden) return; const i = (at + 1) % arts[0].length; clock = setTimeout(() => { bring(i).catch(() => {}); clock = setTimeout(() => show(i), 2500); }, 4500); }
new IntersectionObserver(([e]) => { seen = e.isIntersecting; next(); }).observe($('.hero')); document.addEventListener('visibilitychange', next);

// --- around you: a few offers and the shops of the chosen governorate, street by street
const look = () => ({ dark: dark(), lang }), place = () => centres?.[CODES[gov]] ?? { lat: 33.513, lng: 36.292 };
let turn = 0;
async function offers() {
  const now = ++turn, list = $('#cards'); if (!list.children.length) list.replaceChildren(...[0, 1, 2, 3].map(() => h('li.wait', { 'aria-hidden': 'true' })));
  const page = await get('/public/offers', { governorate: CODES[gov], limit: 4 }).catch(() => null); if (now !== turn) return;
  list.replaceChildren(...(page?.items.length ? page.items.map((o, i) => card(o, { i, to: 'offers.html' })) : [h('li.fine', null, t('noneHere'))]));
}
let asked = 0;
function shops(box) {
  clearTimeout(asked); asked = setTimeout(async () => {
    const q = box.map((v, i) => (i < 2 ? Math.floor(v * 1e4) : Math.ceil(v * 1e4)) / 1e4).join(','), found = await get('/shops', { bbox: q }).catch(() => null);
    street?.pins((found?.items ?? []).map((s) => ({ kind: 'shop', lat: s.lat, lng: s.lng, name: s.name, id: s.id, order: 10, image: ['dot', '', '', 1].join('|') })));
  }, 160);
}
const note = (text) => { $('#mapNote').hidden = !text; $('#mapNote').textContent = text ?? ''; };
async function map() {
  if (street || !near) return; near = false; note(t('wait'));
  const { streetMap, zoomFor } = await import('./market/map.js'), box = $('#street');
  try {
    street = await streetMap(box, { tiles: config?.map?.tilejson_url, note: config?.map?.attribution, look: look(), center: place(), zoom: zoomFor(box, 14.4), names: 14, calm: { 'CooperativeGesturesHandler.WindowsHelpText': t('ctrl'), 'CooperativeGesturesHandler.MacHelpText': t('ctrl'), 'CooperativeGesturesHandler.MobileHelpText': t('twoFingers') }, on: { move: shops, pick: () => { location.href = 'offers.html'; }, slow: () => note(word('mapFail')) } }); note('');
  } catch { note(word('mapFail')); }
}
new IntersectionObserver(([e], me) => { if (!e.isIntersecting) return; me.disconnect(); near = true; map(); }, { rootMargin: '500px' }).observe($('#street'));
$('#place').addEventListener('change', (e) => { gov = Number(e.target.value); keep('gov', gov); keep('offers.all', 'no'); offers(); street?.go({ center: [place().lng, place().lat], zoom: 14.4 }); });

// --- your own offer starts here: your photograph, your name for it. offers.html goes on from there.
let photo = null;
$('#photo').addEventListener('change', async (e) => {
  const [f] = e.target.files; if (!f) return; $('#snapSay').textContent = '';
  try { photo = await small(f); $('#shown').src = photo; $('#shown').hidden = false; $('.snap b').textContent = t('snapAgain'); $('.snap').classList.add('full-pic'); } catch { $('#snapSay').textContent = t('badPic'); }
});
$('#start').addEventListener('submit', (e) => {
  e.preventDefault(); try { sessionStorage.setItem('draft', JSON.stringify({ title: $('#what').value.trim(), photo })); } catch { /* the next page asks again */ } location.href = 'offers.html#sell';
});

// --- languages
function speak() {
  root.lang = lang; root.dir = lang === 'ar' ? 'rtl' : 'ltr'; document.title = t('title');
  for (const e of $$('[data-t]')) e.textContent = t(e.dataset.t); for (const e of $$('[data-label]')) e.setAttribute('aria-label', t(e.dataset.label));
  if (photo) $('.snap b').textContent = t('snapAgain'); $('#what').placeholder = t('whatEg'); $('#lang').lang = lang === 'ar' ? 'en' : 'ar'; $('#sample').hidden = !demo; if (street) note('');
  $('#place').replaceChildren(...GOVS.map((g, i) => h('option', { value: i }, mine(g)))); $('#place').value = gov;
  $('#steps').replaceChildren(...t('how').map((x) => h('li', null, h('h3', null, x.h), h('p', null, x.p))));
  $('#safe').replaceChildren(...t('safe').map((x) => h('div', null, h('dt', null, x.h), h('dd', null, x.p))));
  $('#govs').replaceChildren(...GOVS.map((g, i) => h('a', { href: 'offers.html', style: `--motif:url(img/motif_${g[0]}.png)`, onclick: () => { keep('gov', i); keep('offers.all', 'no'); } }, h('i', { 'aria-hidden': 'true' }), mine(g))));
  whoIs(); sign(); showMode(); offers(); dispatchEvent(new Event('theme'));
}
$('#lang').addEventListener('click', () => { const y = scrollY, at = $$('main > section').find((s) => s.getBoundingClientRect().bottom > 80), top = at?.getBoundingClientRect().top; setLang(lang === 'ar' ? 'en' : 'ar'); speak(); if (y > 4 && at) scrollBy({ top: at.getBoundingClientRect().top - top, behavior: 'instant' }); });
addEventListener('theme', () => street?.look(look()));
onSession(whoIs);
speak();
Promise.all([get('/config').then((c) => { config = c; }).catch(() => {}), get('/governorates').then((l) => { centres = Object.fromEntries(l.map((g) => [g.code, g.center])); }).catch(() => {})]).then(map);
