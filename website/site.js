// The first page: five pictures, the offers and streets around you, and the start of your own offer.
import { get, post, demo, user, onSession } from './market/api.js';
import { $, $$, h, t as word, wrong, lang, setLang, keep, dark, mine, card, small, root } from './market/ui.js';
import { CODES } from './market/words.js';
import { SOCIAL } from './market/config.js';
import { ornament } from './market/ornament.js';

const t = (k) => TEXT[lang][k], whoIs = () => { $('#who span').textContent = user()?.first_name || word(user() ? 'me' : 'enter'); $('#reach').hidden = Boolean(user()); };
let gov = Math.min(13, Math.max(0, Number(keep('gov')) || 0)), street = null, config = null, centres = null, near = false;

// --- five pictures tell the service, each with its own line. The next one is fetched only shortly before its turn; they begin with the wheat, and after one round it stays.
const pictures = $$('.story img'), still = matchMedia('(prefers-reduced-motion: reduce)'); let at = 0, stay = still.matches, clock = 0, seen = true, round = false;
const bring = (i) => { const e = pictures[i]; if (e.dataset.src) { e.src = e.dataset.src; delete e.dataset.src; } return e.decode(); };
const sign = () => {
  $('#lines').replaceChildren(...t('lines').map(([a, b], i) => h('span', { className: i === at ? 'on' : '', 'aria-hidden': i === at ? null : 'true' }, a, h('br'), b)));
  $('.story').setAttribute('aria-label', t('lines')[at][2]); $('#hold').textContent = t(stay ? 'goOn' : 'hold'); root.classList.toggle('quiet', stay || !seen);
};
async function show(i) {
  try { await bring(i); } catch { return; } if (!i) round = true; at = i; pictures.forEach((e, k) => e.classList.toggle('on', k === i)); $('.story').setAttribute('aria-label', t('lines')[i][2]);
  $$('#lines span').forEach((e, k) => { e.classList.toggle('on', k === i); e.toggleAttribute('aria-hidden', k !== i); if (k !== i) e.setAttribute('aria-hidden', 'true'); }); next();
}
function next() { clearTimeout(clock); root.classList.toggle('quiet', stay || !seen); if (stay || !seen || document.hidden || round) return; const to = (at + 1) % pictures.length; clock = setTimeout(() => { bring(to).catch(() => {}); clock = setTimeout(() => show(to), 2500); }, 4500); }
$('#hold').addEventListener('click', () => { stay = !stay; $('#hold').textContent = t(stay ? 'goOn' : 'hold'); next(); });  // for the keyboard: shown only when it has the focus
$('.story').addEventListener('click', () => show((at + 1) % pictures.length));
new IntersectionObserver(([e]) => { seen = e.isIntersecting; next(); }).observe($('.sky')); document.addEventListener('visibilitychange', next);

// --- around you: a few offers and the shops of the chosen governorate, street by street
const look = () => ({ dark: dark(), lang }), place = () => centres?.[CODES[gov]] ?? { lat: 33.513, lng: 36.292 };
let turn = 0;
async function offers() {
  const now = ++turn, list = $('#cards'); if (!list.children.length) list.replaceChildren(...[0, 1, 2, 3, 4].map(() => h('li.wait', { 'aria-hidden': 'true' })));
  const page = await get('/public/offers', { governorate: CODES[gov], limit: 10 }).catch(() => null); if (now !== turn) return;
  list.replaceChildren(...(page?.items.length ? page.items.map((o, i) => card(o, { i, to: 'offers.html' })) : [h('li.none', null, t('noneHere'))]));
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

// --- write to us: a complaint or an idea, and our pages elsewhere
const SIGN = {
  whatsapp: '<path d="M12 3a9 9 0 0 0-7.700 13.600L3 21l4.500-1.200A9 9 0 1 0 12 3z"/><path fill="currentColor" stroke="none" d="M8.900 7.600c-.4 0-1.300.7-1.300 2 0 2.600 4 6.700 6.900 6.700 1.300 0 2.100-1 2.100-1.600 0-.5-2.100-1.600-2.500-1.600s-.9 1.100-1.300 1.100c-.5 0-3-2.300-3-2.900 0-.4.9-.8.9-1.300 0-.4-.8-2.400-1.800-2.400z"/>',
  instagram: '<rect x="3.500" y="3.500" width="17" height="17" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="16.800" cy="7.200" r="1.100" fill="currentColor" stroke="none"/>',
  facebook: '<circle cx="12" cy="12" r="9"/><path d="M12.600 21v-9.500c0-2 .8-3 2.900-3M9.500 13h5.500"/>',
};
const pages = () => $('#social').replaceChildren(...Object.entries(SIGN).map(([k, d]) => { const e = h(SOCIAL[k] ? 'a' : 'div', SOCIAL[k] ? { href: SOCIAL[k], target: '_blank', rel: 'noopener' } : null); e.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.800" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`; e.append(t(k)); if (!SOCIAL[k]) e.append(h('small', null, t('soon'))); return e; }));
$('#letter').addEventListener('submit', async (e) => {
  e.preventDefault(); const f = e.target, say = $('#letterSay'), b = $('button', f); say.className = 'fine'; say.textContent = ''; b.disabled = true;
  try { await post('/complaints', { kind: f.elements.kind.value, note: f.elements.note.value.trim(), contact: user() ? null : f.elements.contact.value.trim() || null }); f.reset(); say.textContent = t(demo ? 'sentDemo' : 'sentOk'); } catch (x) { say.textContent = wrong(x); say.classList.add('bad'); } finally { b.disabled = false; }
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
  pages(); whoIs(); sign(); showMode(); offers(); dispatchEvent(new Event('theme'));
}
$('#lang').addEventListener('click', () => { const y = scrollY, at = $$('main > section').find((s) => s.getBoundingClientRect().bottom > 80), top = at?.getBoundingClientRect().top; setLang(lang === 'ar' ? 'en' : 'ar'); speak(); if (y > 4 && at) scrollBy({ top: at.getBoundingClientRect().top - top, behavior: 'instant' }); });
addEventListener('theme', () => street?.look(look()));
onSession(whoIs); $('.sky').prepend(ornament());
speak();
Promise.all([get('/config').then((c) => { config = c; }).catch(() => {}), get('/governorates').then((l) => { centres = Object.fromEntries(l.map((g) => [g.code, g.center])); }).catch(() => {})]).then(map);
