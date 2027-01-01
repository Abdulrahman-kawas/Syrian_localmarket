// The first page: what Lamma is, its story, the offers and streets around you, how it works, and writing to us at the very end.
import { get, post, demo, user, onSession } from './market/api.js';
import { $, $$, h, t as word, wrong, lang, setLang, keep, dark, mine, card, coloured, root } from './market/ui.js';
import { CODES } from './market/words.js';
import { SOCIAL } from './market/config.js';
import { ornament } from './market/ornament.js';

const t = (k) => TEXT[lang][k], whoIs = () => { $('#who span').textContent = user()?.first_name || word(user() ? 'me' : 'enter'); $('#reach').hidden = $('#gate').hidden = Boolean(user()); };
let gov = Math.min(13, Math.max(0, Number(keep('gov')) || 0)), street = null, config = null, centres = null, near = false, me = null;
const PEOPLE = ['story/shop.webp', 'story/hands.webp', 'story/pick.webp', 'photo/sheep.webp'];  // the four pictures of the story

// --- around you: a few offers and the shops of the chosen governorate, street by street
const look = () => ({ dark: dark(), lang }), place = () => me ?? centres?.[CODES[gov]] ?? { lat: 33.513, lng: 36.292 };
let turn = 0;
async function offers() {
  const now = ++turn, list = $('#cards'); if (!list.children.length) list.replaceChildren(...[0, 1, 2, 3, 4].map(() => h('li.wait', { 'aria-hidden': 'true' })));
  // somebody who is signed in and has said where they are gets the nearest, with price and distance; everybody else what there is in the governorate
  const close = me && user() ? await get('/listings', { lat: me.lat, lng: me.lng, radius_km: 25, sort: 'nearest', limit: 10 }).catch(() => null) : null;
  const signed = Boolean(close?.items.length), page = signed ? close : await get('/public/offers', { governorate: CODES[gov], limit: 10 }).catch(() => null); if (now !== turn) return;
  list.replaceChildren(...(page?.items.length ? page.items.map((o, i) => card(o, { i, signed, to: 'offers.html' })) : [h('li.none', null, t('noneHere'))])); coloured($('#motif'), gov);
  if (me) say(signed ? 'hereNear' : 'hereGov');
}
const say = (k, o) => { said = [k, o]; $('#here').textContent = k ? t(k).replace('{c}', o ?? '') : ''; }; let said = [];
let asked = 0;
function shops(box) {
  clearTimeout(asked); asked = setTimeout(async () => {
    const q = box.map((v, i) => (i < 2 ? Math.floor(v * 1e4) : Math.ceil(v * 1e4)) / 1e4).join(','), found = await get('/shops', { bbox: q }).catch(() => null);
    street?.pins([...(found?.items ?? []).map((s) => ({ kind: 'shop', lat: s.lat, lng: s.lng, name: s.name, id: s.id, order: 10, image: 'dot|||1' })), ...(me ? [{ kind: 'me', ...me, order: 0, image: 'me|||' }] : [])]);
  }, 160);
}
const note = (text) => { $('#mapNote').textContent = text; };
async function map() {
  if (street || !near) return; near = false; note(t('wait'));
  const { streetMap, zoomFor } = await import('./market/map.js'), box = $('#street');
  try {
    street = await streetMap(box, { tiles: config?.map?.tilejson_url, note: config?.map?.attribution, look: look(), center: place(), zoom: zoomFor(box, 14.4), names: 14, calm: { 'CooperativeGesturesHandler.WindowsHelpText': t('ctrl'), 'CooperativeGesturesHandler.MacHelpText': t('ctrl'), 'CooperativeGesturesHandler.MobileHelpText': t('twoFingers') }, on: { move: shops, pick: (p) => { if (p.kind === 'shop') location.href = 'offers.html'; }, slow: () => note(word('mapFail')) } }); note(t('streets'));
  } catch { note(word('mapFail')); }
}
new IntersectionObserver(([e], watch) => { if (!e.isIntersecting) return; watch.disconnect(); near = true; map(); }, { rootMargin: '500px' }).observe($('#street'));
const move = (i) => { gov = i; keep('gov', i); keep('offers.all', 'no'); $('#place').value = i; offers(); street?.go({ center: [place().lng, place().lat], zoom: 14.4 }); };
$('#place').addEventListener('change', (e) => { me = null; say(); move(Number(e.target.value)); });

// --- near me: the browser asks for the place, and it goes nowhere but into this search. Whoever says no picks a governorate.
const toOffers = () => $('#around').scrollIntoView({ behavior: 'smooth' });
$('#near').addEventListener('click', () => {
  const b = $('#near'), done = (k, o) => { b.disabled = false; $('span', b).textContent = t('near'); if (k) say(k, o); toOffers(); };
  if (!navigator.geolocation) return done('noPlace'); b.disabled = true; $('span', b).textContent = t('locating');
  navigator.geolocation.getCurrentPosition(async ({ coords }) => {
    const at = { lat: Math.round(coords.latitude * 1e5) / 1e5, lng: Math.round(coords.longitude * 1e5) / 1e5 };
    try { const c = await get('/geo/coverage', at), name = c[`country_name_${lang}`]; if (!c.supported) return done(name ? 'away' : 'sea', name); me = at; move(Math.max(0, CODES.indexOf(c.governorate ?? CODES[gov]))); done(); } catch (e) { done(); $('#here').textContent = wrong(e); }
  }, () => done('noPlace'), { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 });
});

// --- write to us: a complaint or an idea, and our pages elsewhere
const SIGN = {
  whatsapp: '<path d="M12 3a9 9 0 0 0-7.700 13.600L3 21l4.500-1.200A9 9 0 1 0 12 3z"/><path fill="currentColor" stroke="none" d="M8.900 7.600c-.4 0-1.300.7-1.300 2 0 2.600 4 6.700 6.900 6.700 1.300 0 2.100-1 2.100-1.600 0-.5-2.100-1.600-2.500-1.600s-.9 1.100-1.300 1.100c-.5 0-3-2.300-3-2.900 0-.4.9-.8.9-1.300 0-.4-.8-2.400-1.800-2.400z"/>',
  instagram: '<rect x="3.500" y="3.500" width="17" height="17" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="16.800" cy="7.200" r="1.100" fill="currentColor" stroke="none"/>',
  facebook: '<circle cx="12" cy="12" r="9"/><path d="M12.600 21v-9.500c0-2 .8-3 2.900-3M9.500 13h5.500"/>',
};
const pages = () => $('#social').replaceChildren(...Object.entries(SIGN).map(([k, d]) => { const e = h(SOCIAL[k] ? 'a' : 'span', SOCIAL[k] ? { href: SOCIAL[k], target: '_blank', rel: 'noopener' } : null); e.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.800" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`; e.append(t(k)); if (!SOCIAL[k]) e.append(h('small', null, t('soon'))); return h('li', null, e); }));
$('#letter').addEventListener('submit', async (e) => {
  e.preventDefault(); const f = e.target, say = $('#letterSay'), b = $('button', f); say.className = 'fine'; say.textContent = ''; b.disabled = true;
  try { await post('/complaints', { kind: f.elements.kind.value, note: f.elements.note.value.trim(), contact: user() ? null : f.elements.contact.value.trim() || null }); f.reset(); say.textContent = t(demo ? 'sentDemo' : 'sentOk'); } catch (x) { say.textContent = wrong(x); say.classList.add('bad'); } finally { b.disabled = false; }
});

// --- languages
function speak() {
  root.lang = lang; root.dir = lang === 'ar' ? 'rtl' : 'ltr'; document.title = t('title');
  for (const e of $$('[data-t]')) e.textContent = t(e.dataset.t); for (const e of $$('[data-label]')) e.setAttribute('aria-label', t(e.dataset.label));
  $('#lang').lang = lang === 'ar' ? 'en' : 'ar'; $('#sample').hidden = !demo; if (street) note(t('streets')); say(...said);
  $('#place').replaceChildren(...GOVS.map((g, i) => h('option', { value: i }, mine(g)))); $('#place').value = gov;
  $('#people').replaceChildren(...t('people').map(([a, b], i) => h('li', null, h('img', { src: PEOPLE[i], className: `p${i + 1}`, alt: '', loading: 'lazy', decoding: 'async', width: 900, height: 600 }), h('div', null, h('h3', null, a), h('p', null, b)))));
  $('#steps').replaceChildren(...t('steps').map(([a, b]) => h('li', null, h('h3', null, a), h('p', null, b)))); $('#safe').replaceChildren(...t('safe').map((x) => h('li', null, x)));
  $('#prices').replaceChildren(...t('prices').map(([a, b]) => h('div', null, h('dt', null, a), h('dd', null, b))));
  pages(); whoIs(); showMode(); offers(); dispatchEvent(new Event('theme'));
}
$('#lang').addEventListener('click', () => { const y = scrollY, at = $$('main > section').find((s) => s.getBoundingClientRect().bottom > 80), top = at?.getBoundingClientRect().top; setLang(lang === 'ar' ? 'en' : 'ar'); speak(); if (y > 4 && at) scrollBy({ top: at.getBoundingClientRect().top - top, behavior: 'instant' }); });
addEventListener('theme', () => street?.look(look()));
onSession(whoIs); $('.sky').prepend(ornament({ cut: true })); new IntersectionObserver(([e]) => root.classList.toggle('quiet', !e.isIntersecting)).observe($('.sky'));  // what nobody sees does not move
speak();
Promise.all([get('/config').then((c) => { config = c; }).catch(() => {}), get('/governorates').then((l) => { centres = Object.fromEntries(l.map((g) => [g.code, g.center])); }).catch(() => {})]).then(map);
