// The offers page. Anybody looks around; price, place, giver and reserving come after signing in.
import { APP } from './config.js';
import { get, post, signIn, signOut, user, onSession, demo, Refused } from './api.js';
import { WORDS, CODES, STILL } from './words.js';
import { syria } from './syria3d.js';

const $ = (s, at = document) => at.querySelector(s), $$ = (s, at = document) => [...at.querySelectorAll(s)], root = document.documentElement;
const keep = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch { return null; } };
const dark = () => isNight();  // react.js
let lang = keep('lang') === 'en' ? 'en' : 'ar', gov = Math.min(13, Math.max(0, Number(keep('gov')) || 0));
const S = { all: keep('offers.all') !== 'no', type: '', cat: '', q: '', sort: 'ending_soon', me: null, ids: null, items: [], next: null, total: 0, cats: [], config: null, street: null };

export const t = (k, o = {}) => { const v = k.split('.').reduce((a, b) => a?.[b], WORDS[lang]); return typeof v === 'string' ? v.replace(/\{(\w+)\}/g, (_, x) => o[x] ?? '') : v; };
/** h('p.fine', {onclick}, 'text', child, …): text is always set as text, never as HTML. */
export function h(tag, props, ...kids) {
  const [name, ...cls] = tag.split('.'), e = document.createElement(name); if (cls.length) e.className = cls.join(' ');
  for (const [k, v] of Object.entries(props ?? {})) { if (v === undefined || v === null || v === false) continue; if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k in e && k !== 'list' && k !== 'form') e[k] = v; else e.setAttribute(k, v === true ? '' : v); }
  e.append(...kids.flat().filter((k) => k !== null && k !== undefined && k !== false)); return e;
}
const many = (n) => t(`offers.${n === 1 ? 'one' : n === 2 ? 'two' : lang === 'ar' && n % 100 >= 3 && n % 100 <= 10 ? 'few' : 'many'}`, { n: n.toLocaleString('en-US') });
const money = (m) => t('money', { n: Number(m).toLocaleString('en-US') });
const far = (m) => m === null || m === undefined ? null : m < 950 ? t('m', { n: Math.round(m / 10) * 10 }) : t('km', { n: (m / 1000).toFixed(m < 9500 ? 1 : 0) });
const PART = new Intl.DateTimeFormat('en-US', { timeZone: 'Asia/Damascus', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: '2-digit', hourCycle: 'h23' });
const cut = (d) => { const p = Object.fromEntries(PART.formatToParts(d).map((x) => [x.type, x.value])); return { ...p, days: Date.UTC(p.year, p.month - 1, p.day) / 864e5 }; };
/** "today 9:30 pm", in Damascus time wherever the reader is. */
export function when(iso) {
  const d = cut(new Date(iso)), n = cut(new Date()), H = Number(d.hour), ago = d.days - n.days, clock = `${(H + 11) % 12 + 1}${d.minute === '00' ? '' : `:${d.minute}`} ${t(H < 12 ? 'am' : H < 16 ? 'noon' : 'pm')}`;
  return `${ago === 0 ? t('today') : ago === 1 ? t('tomorrow') : `${Number(d.day)}/${Number(d.month)}`} ${clock}`;
}
export const wrong = (e) => { const d = e.details ?? {}; return t(e.code === 'GOOGLE_REFUSED' && d.reason === 'use_email' ? 'errors.use_email' : t(`errors.${e.code}`) ? `errors.${e.code}` : 'errors.other', { ...d, until: d.until ?? d.available_at ? when(d.until ?? d.available_at) : '' }); };
const area = (a) => a?.[`name_${lang}`] ?? a?.name_ar ?? '';
const own = (o) => o.image?.url ?? o.images?.[0]?.url, shot = (o) => own(o) ?? `photo/${STILL[o.category] ?? 'carton'}_s.webp`;
/** The giver's photograph. Without one: a photograph of that kind of food, and the card says that it is one. */
const pic = (o, set) => h('span.pic', null, h('img', { src: shot(o), alt: '', ...set }), own(o) ? null : h('small', null, t('anyPic')));
const day = (d) => { const [, m, x] = d.split('-').map(Number); return `${x}/${m}`; };
export const coloured = (e, i) => { const [slug, , , deep, light] = GOVS[i]; for (const [k, v] of [['--g', deep], ['--gl', light], ['--motif', `url(${new URL(`img/motif_${slug}.png`, document.baseURI)})`]]) e.style.setProperty(k, v); return e; };

// ---------- the frame: language, colours, header
function frame() {
  root.lang = lang; root.dir = lang === 'ar' ? 'rtl' : 'ltr'; coloured(root, gov); showMode(); document.title = `${t('title')} · ${t('name')}`;
  for (const e of $$('[data-t]')) e.textContent = t(e.dataset.t); for (const e of $$('[data-label]')) e.setAttribute('aria-label', t(e.dataset.label)); for (const e of $$('[data-hint]')) { e.placeholder = t(e.dataset.hint); e.setAttribute('aria-label', t(e.dataset.hint)); }
  $('#lang').lang = t('otherLang'); $('#demo').hidden = !demo; $('#h1').textContent = S.all ? t('h1') : `${GOVS[gov][lang === 'ar' ? 1 : 2]}: ${t('h1')}`;
  $('#place').replaceChildren(h('option', { value: '' }, t('all')), ...GOVS.map((g, i) => h('option', { value: i }, g[lang === 'ar' ? 1 : 2]))); $('#place').value = S.all ? '' : gov;
  $('#cat').replaceChildren(h('option', { value: '' }, t('cats')), ...S.cats.map((c) => h('option', { value: c.slug }, c[`name_${lang}`]))); $('#cat').value = S.cat;
  $('#sort').replaceChildren(...['ending_soon', ...(S.me ? ['nearest'] : []), 'discount', 'newest'].map((k) => h('option', { value: k }, t(k)))); $('#sort').value = S.sort;
  for (const b of $$('[data-type]')) b.setAttribute('aria-pressed', b.dataset.type === S.type);
  const u = user(); const who = $('#who'); who.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4.5 20.5c.8-4 3.7-6 7.5-6s6.7 2 7.5 6"/></svg><span></span>'; who.lastChild.textContent = u ? u.first_name : t('enter'); who.classList.toggle('in', !!u); who.setAttribute('aria-label', who.lastChild.textContent); $('#mineLink').hidden = !u; $('#q').hidden = $('#sort').hidden = !u;
  $('#wide').hidden = !S.street && S.all; $('#toStreets').hidden = !!S.street; $('#zoom').hidden = !S.street; country.set({ chosen: S.all ? null : CODES[gov] }); cards();
}
const pick = (i) => spread(() => {  // i: a governorate, or null for the whole country
  S.all = i === null; keep('offers.all', S.all ? 'yes' : 'no'); if (i !== null) { gov = i; keep('gov', i); } S.ids = null; frame(); S.street?.look(sight());
  if (S.street) { if (i === null) toCountry(); else S.street.go({ center: [centre().lng, centre().lat], zoom: 12.6 }); }
  load();
});
const country = syria($('#country'), { onPick: (code) => pick(code ? CODES.indexOf(code) : null), name: (i, n) => `${GOVS[i][lang === 'ar' ? 1 : 2]}: ${many(n)}` });

// ---------- the list
let turn = 0;
async function load(more = false) {
  const mine = ++turn, u = user(); if (!more) root.classList.add('busy');
  try {
    if (u) {
      const page = await get('/listings', S.ids ? { ids: S.ids.join(',') } : { governorate: S.me || S.all ? null : CODES[gov], offer_type: S.type, category: S.cat, q: S.q.length > 1 ? S.q : null, sort: S.sort, lat: S.me?.lat, lng: S.me?.lng, radius_km: S.me ? 25 : null, limit: 20, cursor: more ? S.next : null });
      if (mine !== turn) return; S.items = more ? [...S.items, ...page.items] : page.items; S.next = page.has_more ? page.next_cursor : null; S.total = null;
    } else {
      const page = await get('/public/offers', { governorate: S.all ? null : CODES[gov], offer_type: S.type, category: S.cat, limit: 24 });
      if (mine !== turn) return; S.items = page.items; S.total = page.total; S.next = null;
    }
    S.failed = null;
  } catch (e) { if (mine !== turn) return; S.failed = e; if (!more) S.items = []; }
  root.classList.remove('busy'); cards(more);
}
function card(o, i) {
  const at = CODES.indexOf(o.governorate), u = user(), away = u && far(o.distance_m), giver = o.provider && (o.provider.name ?? t('house'));
  const e = h(`a.card.lean${o.offer_type === 'free' ? '.gift' : ''}`, { href: `#offer=${o.id}`, 'data-id': o.id }, pic(o, { width: 480, height: 480, loading: i > 5 ? 'lazy' : 'eager', decoding: 'async' }), o.offer_type === 'free' ? h('b.tag.free', null, t('free')) : o.discount_percent ? h('b.tag', { dir: 'ltr' }, `-${o.discount_percent}%`) : null,
    h('span.txt', null, h('strong', null, o.title), h('span.by', null, giver ? h('span', null, giver) : null, giver && o.provider.verified ? h('i.ok', { title: t('verified') }, '✓') : null, h('span', null, [area(o.area), away && (o.location_exact ? away : t('about', { d: away }))].filter(Boolean).join('، '))),
      u ? h('span.cost', null, h('b', null, o.price ? money(o.price) : t('free')), o.original_price && o.price ? h('s', null, money(o.original_price)) : null) : h('span.ask', null, t('see')), h('span.till', null, o.expiry_date ? t('good', { d: day(o.expiry_date) }) : t('till', { t: when(o.pickup_end) }))));
  return h('li', { style: `--i:${i % 20}` }, at < 0 ? e : coloured(e, at));
}
function cards(more = false) {
  const list = $('#cards'), had = more ? list.children.length : 0; if (!more) list.replaceChildren(); list.append(...S.items.slice(had).map(card));
  const none = !S.items.length && !S.failed && !root.classList.contains('busy'); $('#none').hidden = !none; $('#everywhere').hidden = S.all && !S.type && !S.cat && !S.q; $('#more').hidden = !S.next;
  $('#say').replaceChildren(S.failed ? wrong(S.failed) : none ? '' : user() ? (S.ids ? h('button.link', { type: 'button', onclick: () => { S.ids = null; load(); } }, `${t('only')} · ${t('showAll')}`) : '') : S.total ? h('span', null, h('b', null, many(S.total)), ' ', t('gate')) : '');
  if (S.failed) $('#say').append(' ', h('button.link', { type: 'button', onclick: () => load() }, t('retry')));
}

// ---------- the streets
const sight = () => ({ gov, lang, dark: dark() });
const centre = () => S.centres?.[CODES[gov]] ?? { lat: 33.513, lng: 36.292 };
const note = (text) => { const n = $('#mapNote'); n.hidden = !text; n.textContent = text ?? ''; };
async function toStreets(at, zoom) {
  if (S.street) { if (at) S.street.go({ center: [at.lng, at.lat], zoom: zoom ?? 14.5 }); return S.street; }
  if (S.opening) return S.opening; note(t('loading'));
  return S.opening = (async () => {
    const { streetMap } = await import('./map.js'), box = $('#street'); box.hidden = false; $('#stage').classList.add('streets');
    try { S.street = await streetMap(box, { tiles: S.config?.map?.tilejson_url, note: S.config?.map?.attribution, look: sight(), center: at ?? centre(), zoom: zoom ?? 12.6, on: { move: pins, pick: pressed, street: onStreet, slow: () => note(t('mapFail')) } }); note(''); }
    catch { box.hidden = true; $('#stage').classList.remove('streets'); note(t('mapFail')); }
    S.opening = null; frame(); return S.street;
  })();
}
function toCountry() { S.street?.remove(); S.street = null; $('#street').hidden = true; $('#street').replaceChildren(); $('#stage').classList.remove('streets'); note(''); }
let shown = [], waiting = 0;
const pill = (look, text, mark, on) => [look, text, mark ? 1 : '', on ? 1 : ''].join('|');
function pins(box, zoom) {
  clearTimeout(waiting); waiting = setTimeout(async () => {
    const street = S.street; if (!street) return; const q = box.map((v, i) => (i < 2 ? Math.floor(v * 1e4) : Math.ceil(v * 1e4)) / 1e4).join(','), close = box[2] - box[0] <= .1 && box[3] - box[1] <= .1;
    const [offers, shops] = await Promise.all([user() ? get('/map', { bbox: q, zoom: Math.round(zoom), offer_type: S.type, category: S.cat, q: S.q.length > 1 ? S.q : null }).catch(() => null) : null, close ? get('/shops', { bbox: q }).catch(() => null) : null]);
    if (street !== S.street) return; const busy = new Set();
    shown = (offers?.places ?? []).map((p, i) => { busy.add(p.name); return { kind: 'place', key: p.key, lat: p.lat, lng: p.lng, ...(p.name ? { name: p.name } : {}), ids: p.listing_ids.join(','), tail: 1, order: 100 + i, image: pill(p.free_count === p.listing_count ? 'free' : 'sale', p.free_count === p.listing_count ? t('free') : `${money(p.from_price)}${p.listing_count > 1 ? ` +${p.listing_count - 1}` : ''}`, p.verified) }; });
    shown.push(...(offers?.clusters ?? []).map((c) => ({ kind: 'many', lat: c.lat, lng: c.lng, box: JSON.stringify(c.bbox), order: 200, image: pill(c.free_count === c.count ? 'free' : 'many', String(c.count)) })));
    shown.push(...(shops?.items ?? []).filter((s) => !busy.has(s.name)).map((s) => ({ kind: 'shop', lat: s.lat, lng: s.lng, name: s.name, shop: JSON.stringify(s), order: 10, image: pill('dot', '', '', s.live_offers > 0) })));
    if (S.me) shown.push({ kind: 'me', lat: S.me.lat, lng: S.me.lng, order: 0, image: pill('me', '') });
    hot(null); if (!$('#mapNote').textContent || $('#mapNote').dataset.soft) { note(close ? user() ? '' : t('guestMap') : user() ? '' : t('closer')); $('#mapNote').dataset.soft = '1'; }
  }, 180);
}
// The offer under the mouse lights up on the map.
const hot = (id) => S.street?.pins(id ? shown.map((p) => (p.ids?.split(',').includes(id) ? { ...p, image: `${p.image}1`, order: 999 } : p)) : shown);
for (const [event, on] of [['pointerover', 1], ['focusin', 1], ['pointerout', 0], ['focusout', 0]]) $('#cards').addEventListener(event, (e) => { const c = S.street && e.target.closest('a.card'); if (c && !c.contains(e.relatedTarget)) hot(on ? c.dataset.id : null); });
const refresh = () => { const m = S.street?.map; if (m) { const [[w, s], [e, n]] = m.getBounds().toArray(); pins([w, s, e, n], m.getZoom()); } };
function pressed(p) {
  if (p.kind === 'many') { const [w, s, e, n] = JSON.parse(p.box); return S.street.map.fitBounds([[w, s], [e, n]], { padding: 60, maxZoom: 17 }); }
  if (p.kind === 'place') { const ids = p.ids.split(','); if (ids.length === 1) location.hash = `offer=${ids[0]}`; else { S.ids = ids; load(); $('#cards').scrollIntoView({ block: 'start' }); } return; }
  if (p.kind === 'shop') shopCard(JSON.parse(p.shop));
}
const route = (at) => `https://www.google.com/maps/dir/?api=1&destination=${at.lat},${at.lng}`;
export const addressLine = (a) => !a ? '' : [a.quarter, a.street, a.building && `${t('building')} ${a.building}`, a.floor && `${t('floor')} ${a.floor}`, a.landmark].filter(Boolean).join('، ');
const shopCard = (s) => open([h('h2', null, s.name), h('p.by', null, t(`shopKinds.${s.kind}`) ?? '', ' · ', s.verified ? h('span.mark.ok', null, `${t('verified')} ✓`) : t('unverified')), h('p', null, addressLine(s.address)), s.live_offers === 0 ? h('p.fine', null, t('noOffers')) : null, h('p.row', null, h('a.btn', { href: route(s), target: '_blank', rel: 'noopener' }, t('visit')), user() || s.live_offers === 0 ? null : h('button.btn.line', { type: 'button', onclick: () => door() }, t('see')))]);
async function onStreet(label, name, at) {
  S.street.colourStreet(name); open([h('h2', null, t('shopsOn', { s: label })), h('p.fine', null, t('loading'))]);
  const { items } = await get('/shops/on-street', { street: label, lat: at.lat, lng: at.lng }).catch(() => ({ items: [] }));
  open([h('h2', null, t('shopsOn', { s: label })), items.length ? h('ul.plainlist', null, items.map((s) => h('li', null, h('button.rowbtn', { type: 'button', onclick: () => { S.street.go({ center: [s.lng, s.lat], zoom: 17.5 }); shopCard(s); } }, h('b', null, s.name), h('span', null, s.address?.building ? `${t('building')} ${s.address.building}` : t(`shopKinds.${s.kind}`)))))) : h('p', null, t('noShops'))]);
}
function here() {
  if (!navigator.geolocation) return note(t('noPlace')); note(t('locating'));
  navigator.geolocation.getCurrentPosition(async ({ coords }) => {
    const at = { lat: Math.round(coords.latitude * 1e5) / 1e5, lng: Math.round(coords.longitude * 1e5) / 1e5 }; let c;
    try { c = await get('/geo/coverage', at); } catch (e) { return note(wrong(e)); }
    if (!c.supported) { const name = c[`country_name_${lang}`]; return note(name ? t('away', { c: name }) : t('sea')); }
    note(''); S.me = at; S.sort = 'nearest'; S.all = false; const i = CODES.indexOf(c.governorate); if (i >= 0) { gov = i; keep('gov', i); keep('offers.all', 'no'); } frame(); load(); await toStreets(at, 14.6); refresh();
  }, () => note(t('noPlace')), { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 });
}

// ---------- one dialog for everything
const sheet = $('#sheet'); let onShut = null, tick = 0;
export function open(kids, { name = '', shut = null } = {}) {
  clearInterval(tick); onShut = shut; sheet.className = name; sheet.replaceChildren(h('button.x', { type: 'button', 'aria-label': t('close'), onclick: () => sheet.close() }, '×'), h('div.in', null, kids));
  const title = $('h2', sheet); if (title) { title.id = 'sheetTitle'; sheet.setAttribute('aria-labelledby', 'sheetTitle'); } if (!sheet.open) sheet.showModal(); return sheet;
}
sheet.addEventListener('close', () => { clearInterval(tick); clearTimeout(watch); S.street?.colourStreet(null); const f = onShut; onShut = null; f?.(); });
sheet.addEventListener('click', (e) => { if (e.target === sheet) sheet.close(); });
const home = () => { if (location.hash) history.replaceState(null, '', location.pathname + location.search); };
const oops = (at, e) => { at.textContent = wrong(e); at.classList.add('bad'); };

// ---------- signing in
let afterDoor = null;
export function door(after = null) {
  afterDoor = after; let email = '', google = null, resend = 0; const say = h('p.fine', { role: 'status' }), L = lang;
  const enter = (u) => { sheet.close(); const f = afterDoor; afterDoor = null; frame(); load(); refresh(); f?.(u); };
  const busy = async (f, form, job) => { f?.preventDefault(); say.classList.remove('bad'); say.textContent = ''; const b = $$('button', form); b.forEach((x) => { x.disabled = true; }); try { await job(); } catch (e) { if (!(e instanceof Refused)) throw e; if (e.code === 'NAME_NEEDED') return e; oops(say, e); } finally { b.forEach((x) => { x.disabled = false; }); } return null; };
  function names(d, again) {
    const f = h('form.fields', { onsubmit: async (e) => { await busy(e, f, async () => enter(await again({ first_name: f.elements.a.value.trim(), last_name: f.elements.b.value.trim() }))); } }, h('label', null, t('first'), h('input', { name: 'a', required: true, maxLength: 40, autocomplete: 'given-name', value: d.first_name ?? '' })), h('label', null, t('last'), h('input', { name: 'b', required: true, maxLength: 40, autocomplete: 'family-name', value: d.last_name ?? '' })), h('button.btn.wide', { type: 'submit' }, t('go')));
    open([h('h2', null, t('nameH')), h('p.sub', null, t('nameP')), f, say], { name: 'door' }); f.elements.a.focus();
  }
  function code(dev) {
    const again = h('button.link', { type: 'button', onclick: () => start() }), f = h('form.fields', { onsubmit: async (e) => { const body = (n = {}) => signIn('/auth/email/verify', { email, code: f.elements.c.value.replace(/[٠-٩]/g, (d) => d.charCodeAt(0) - 1632).replace(/\D/g, ''), locale: L, ...(google ? { credential: google } : {}), ...n }); const need = await busy(e, f, async () => enter(await body())); if (need) names(need.details, body); } },
      h('label', null, t('code'), h('input.code', { name: 'c', inputMode: 'numeric', autocomplete: 'one-time-code', required: true, maxLength: 8, dir: 'ltr' })), dev ? h('p.dev', null, t('shown', { code: dev }), ' ', h('button.link', { type: 'button', onclick: () => { f.elements.c.value = dev; f.requestSubmit(); } }, t('fill'))) : null, h('button.btn.wide', { type: 'submit' }, t('confirm')));
    open([h('h2', null, t('codeH')), h('p.sub', null, t('codeP', { email })), f, say, h('p.row', null, again, h('button.link', { type: 'button', onclick: () => first() }, t('change')))], { name: 'door' }); f.elements.c.focus();
    const count = () => { const left = Math.ceil((resend - Date.now()) / 1000); again.disabled = left > 0; again.textContent = left > 0 ? t('againIn', { n: left }) : t('again'); }; count(); tick = setInterval(count, 1000);
    f.elements.c.addEventListener('input', () => { if (/^\D*(\d\D*){6}$/.test(f.elements.c.value)) f.requestSubmit(); });
  }
  const start = async () => { const r = await post('/auth/email/start', { email, locale: L }); resend = Date.now() + r.resend_after * 1000; code(r.dev_code); };
  async function withGoogle({ credential }) {
    google = credential; const body = (n = {}) => signIn('/auth/google', { credential, locale: L, ...n });
    try { enter(await body()); } catch (e) { if (e.code === 'NAME_NEEDED') return names(e.details, body); first(e.details?.email); oops(say, e); if (e.details?.reason !== 'use_email') google = null; }
  }
  function first(fill = '') {
    const id = S.config?.sign_in?.google_client_id, slot = h('div.gsi'), f = h('form.fields', { onsubmit: (e) => { email = f.elements.e.value.trim(); busy(e, f, start); } }, h('label', null, t('mail'), h('input', { name: 'e', type: 'email', required: true, autocomplete: 'email', inputMode: 'email', dir: 'ltr', value: fill || email, placeholder: 'name@example.com' })), h('button.btn.wide', { type: 'submit' }, t('send')));
    open([h('h2', null, t('inH')), h('p.sub', null, t('inP')), id ? slot : null, id ? h('p.or', null, t('or')) : null, f, say], { name: 'door' });
    if (!id) return f.elements.e.focus();
    google_script().then(() => { google_ready(id, withGoogle); globalThis.google.accounts.id.renderButton(slot, { theme: dark() ? 'filled_black' : 'outline', size: 'large', shape: 'pill', text: 'continue_with', locale: L, width: Math.min(360, slot.clientWidth || 300) }); }).catch(() => { slot.remove(); $('.or', sheet)?.remove(); });
  }
  first();
}
let gsi = null, started = false, hand = null;
const google_script = () => gsi ??= new Promise((ok, no) => document.head.append(h('script', { src: 'https://accounts.google.com/gsi/client', async: true, onload: ok, onerror: () => { gsi = null; no(); } })));
const google_ready = (id, then) => { hand = then; if (!started) { started = true; globalThis.google.accounts.id.initialize({ client_id: id, callback: (r) => hand(r), ux_mode: 'popup' }); } };
function account() {
  const u = user(); if (!u) return door();
  open([h('h2', null, `${u.first_name} ${u.last_name ?? ''}`), h('p.sub', null, u.email ?? ''), h('p.row', null, h('a.btn', { href: '#mine' }, t('mine')), h('button.btn.line', { type: 'button', onclick: async () => { sheet.close(); await signOut(); S.sort = 'ending_soon'; frame(); load(); refresh(); } }, t('leave')))]);
}

// ---------- one offer
async function offer(id) {
  if (!user()) {
    const o = S.items.find((x) => x.id === id) ?? await get(`/public/offers/${id}`).catch((e) => { open([h('h2', null, t('title')), h('p', null, wrong(e))], { shut: home }); });
    if (!o) return; open([h('div.pair', null, pic(o), h('div', null, h('h2', null, o.title), h('p.by', null, area(o.area)), h('p', null, t('till', { t: when(o.pickup_end) })), h('p.sub', null, t('gate')), h('button.btn.wide', { type: 'button', onclick: () => door(() => { location.hash = `offer=${id}`; offer(id); }) }, t('inH'))))], { name: 'dish', shut: home });
    const i = CODES.indexOf(o.governorate); if (i >= 0) coloured(sheet, i); return;
  }
  let o; try { o = await get(`/listings/${id}`, S.me ?? {}); } catch (e) { return open([h('h2', null, t('title')), h('p', null, wrong(e))], { shut: home }); }
  const say = h('p.fine', { role: 'status' }), once = crypto.randomUUID(); let n = 1; const most = Math.min(o.max_per_person ?? 1, o.quantity_available ?? 99), free = o.offer_type === 'free', count = h('b', null, '1'), total = h('strong', null, o.price ? money(o.price) : t('free'));
  const step = (d) => { n = Math.max(1, Math.min(most, n + d)); count.textContent = n; if (o.price) total.textContent = money(o.price * n); };
  const take = h('button.btn.wide', { type: 'button', onclick: async () => { take.disabled = true; try { const c = await post('/claims', { listing_id: o.id, quantity: n }, { once }); location.hash = `claim=${c.id}`; } catch (e) { take.disabled = false; oops(say, e); } } }, t(free ? 'takeFree' : 'take'));
  const home_ = o.provider.kind === 'individual', trust = o.trust ?? {}, line = (k, ...v) => v.some(Boolean) ? h('div', null, h('dt', null, k), h('dd', null, ...v)) : null;
  open([h('div.pair', null, pic(o), h('div', null, h('h2', null, o.title),
    h('p.cost', null, total, o.original_price && o.price ? h('s', null, money(o.original_price)) : null, o.discount_percent && o.price ? h('b.off', { dir: 'ltr' }, `-${o.discount_percent}%`) : null),
    h('p.by', null, h('b', null, o.provider.name ?? t('house')), ' ', trust.verified ? h('i.ok', null, '✓') : null, ' ', trust.deals ? t('deals', { n: trust.deals, p: trust.people }) : t('firstDeal')),
    o.description ? h('p', null, o.description) : null,
    h('dl.facts', null, line(t('when'), `${t('from', { t: when(o.pickup_start) })} ${t('till', { t: when(o.pickup_end) })}`), line(t('where'), home_ ? `${area(o.area)}. ${t('whereHome')}` : [area(o.area), addressLine(o.address) || o.address_note].filter(Boolean).join('، '), o.location?.exact ? h('button.link', { type: 'button', onclick: async () => { sheet.close(); $('#stage').scrollIntoView({ block: 'start' }); await toStreets(o.location, 17); } }, t('map')) : null),
      line(t('phone'), o.phone && h('a', { href: `tel:${o.phone}`, dir: 'ltr' }, o.phone)), line(t('contains'), (o.contains ?? []).map((c) => t(`foods.${c}`)).join('، ')), line(t('store'), o.storage_note), line(t(o.expiry_class ?? 'best_before') ?? t('best_before'), o.expiry_date)),
    o.is_mine ? h('p.sub', null, t('mineIs')) : o.my_claim ? h('a.btn.wide', { href: `#claim=${o.my_claim.id}` }, t('openHeld')) : o.claim_block ? h('p.sub', null, wrong({ code: o.claim_block.code ?? o.claim_block, details: o.claim_block })) : [free ? h('p.fine', null, t('portion')) : null, !free && most > 1 ? h('p.count', null, h('span', null, t('amount')), h('button', { type: 'button', 'aria-label': t('less'), onclick: () => step(-1) }, '−'), count, h('button', { type: 'button', 'aria-label': t('plus'), onclick: () => step(1) }, '+')) : null, take, free ? null : h('p.fine', null, t('pay'))],
    say, h('button.link', { type: 'button', onclick: async (e) => { try { await navigator.clipboard.writeText(location.href); e.target.textContent = t('copied'); } catch { /* no clipboard here: the address bar has it */ } } }, t('share'))))], { name: 'dish', shut: home });
  const i = CODES.indexOf(o.governorate); if (i >= 0) coloured(sheet, i);
}

// ---------- my pickups, and the number that is shown at the door
async function mine(state = 'open') {
  if (!user()) return door(() => mine()); const tabs = h('div.seg', { role: 'group' }, ['open', 'closed'].map((k) => h('button', { type: 'button', 'aria-pressed': k === state, onclick: () => mine(k) }, t(k)))), box = h('div', null, h('p.fine', null, t('loading')));
  open([h('h2', null, t('mineH')), tabs, box], { shut: home });
  try { const { items } = await get('/claims', { role: 'receiver', state, limit: 50 }); box.replaceChildren(items.length ? h('ul.plainlist', null, items.map((c) => h('li', null, h('a.rowbtn', { href: `#claim=${c.id}` }, h('img', { src: shot(c.listing), alt: '', width: 56, height: 56 }), h('b', null, c.listing.title), h('span', null, t(`states.${c.state}`)))))) : h('p.sub', null, t('noMine'))); } catch (e) { box.replaceChildren(h('p', null, wrong(e))); }
}
let watch = 0;
async function claim(id) {
  if (!user()) return door(() => claim(id)); let c; try { c = await get(`/claims/${id}`); } catch (e) { return open([h('h2', null, t('mineH')), h('p', null, wrong(e))], { shut: home }); }
  clearTimeout(watch); const back = h('a.link', { href: '#mine' }, t('mineH')), kit = c.proof_kit, place = c.pickup, say = h('p.fine', { role: 'status' });
  const stop = h('button.link', { type: 'button', onclick: () => { stop.replaceWith(h('span.row', null, t('sure'), h('button.link', { type: 'button', onclick: async () => { try { await post(`/claims/${id}/cancel`); } catch (e) { return oops(say, e); } claim(id); load(); refresh(); } }, t('yes')), h('button.link', { type: 'button', onclick: () => claim(id) }, t('no')))); } }, t('cancel'));
  if (c.state === 'completed') return open([h('div.done', null, h('img', { src: shot(c.listing), alt: '', width: 200, height: 200 }), h('h2', null, t('doneH')), h('p', { dir: 'auto' }, t('doneP', { n: c.record_no })), back)], { shut: home, name: 'won' });
  if (c.state === 'awaiting_giver') { open([h('h2', null, t('waitH')), h('p.sub', null, t('waitP', { t: when(c.accept_by) })), h('p', null, h('b', null, c.listing.title)), say, h('p.row', null, stop, back)], { shut: home }); watch = setTimeout(() => sheet.open && location.hash.includes(id) && claim(id), 8000); return; }
  if (c.state !== 'reserved' || !kit) return open([h('h2', null, c.listing.title), h('p.sub', null, t(`states.${c.state}`)), back], { shut: home });
  const { keyOf, bytes, stepOf, numberAt, qrText } = await import('./proof.js'), qr = (await import('../vendor/qrcode.mjs')).default, key = await keyOf(bytes(kit.live_key)), token = bytes(kit.qr_token);
  const num = h('output.number', { dir: 'ltr' }), pic = h('img', { alt: '', width: 96, height: 96 }), square = h('canvas', { width: 1, height: 1, role: 'img', 'aria-label': 'QR' }), ring = h('i.ring'); let ahead = new Date(c.server_time) - Date.now(), step = 0;
  open([h('h2', null, t('showH')), h('p.sub', null, t('showP')), h('div.proof', null, h('div.live', null, pic, num, ring), square), h('p.paper', null, t('backup'), h('b', { dir: 'ltr' }, ` ${kit.pickup_code.slice(0, 3)} ${kit.pickup_code.slice(3)}`)), h('dl.facts', null, h('div', null, h('dt', null, c.listing.title), h('dd', null, `${c.quantity} × `, c.total_price ? money(c.total_price) : t('free'))), h('div', null, h('dt', null, t('where')), h('dd', null, [c.provider?.name ?? c.counterparty?.first_name, addressLine(place?.address) || place?.address_note].filter(Boolean).join('، '), ' ', place?.lat ? h('a.link', { href: route(place), target: '_blank', rel: 'noopener' }, t('route')) : null, c.counterparty?.phone ? h('a', { href: `tel:${c.counterparty.phone}`, dir: 'ltr' }, ` ${c.counterparty.phone}`) : null))), h('p.fine', null, t('until', { t: when(c.hold_expires_at) })), say, h('p.row', null, stop, back)], { shut: home, name: 'show' });
  async function paint(s) {
    if (s === step) return; step = s; const n = await numberAt(key, s); num.textContent = n; pic.src = `img/pic_${n[0]}.webp`; num.classList.remove('new'); void num.offsetWidth; num.classList.add('new');
    const code = qr(8, 'M'); code.addData(await qrText(token, key, s), 'Alphanumeric'); code.make(); const m = code.getModuleCount(), k = 5, q = 4, pen = square.getContext('2d'); square.width = square.height = (m + 2 * q) * k; pen.fillStyle = '#fff'; pen.fillRect(0, 0, square.width, square.width); pen.fillStyle = '#14201F'; for (let y = 0; y < m; y++) for (let x = 0; x < m; x++) if (code.isDark(y, x)) pen.fillRect((x + q) * k, (y + q) * k, k, k);
  }
  const clock = () => { const ms = Date.now() + ahead; paint(stepOf(ms)); ring.style.setProperty('--left', 1 - ms % 60000 / 60000); }; clock(); tick = setInterval(clock, 500);
  const look = async () => { if (!sheet.open || !location.hash.includes(id)) return; if (document.visibilityState === 'visible') try { const p = await post(`/claims/${id}/presence`, { showing_step: step }); ahead = new Date(p.server_time) - Date.now(); say.textContent = ''; if (p.claim_state !== 'reserved') return claim(id); } catch (e) { if (e.code === 'OFFLINE') say.textContent = t('offline'); else if (e.status === 409 || e.status === 404) return claim(id); } watch = setTimeout(look, 4000); }; look();
}

// ---------- addresses inside the page, and the start
function go() {
  const [k, v] = location.hash.slice(1).split('='); if (k === 'offer' && v) return offer(v); if (k === 'claim' && v) return claim(v); if (k === 'mine') return mine(); if (sheet.open && !k) sheet.close();
  if (k === 'add') return import('./shop.js').then((m) => m.addShop({ S, sight, centre, home, door, done(p) { home(); toStreets(p, 17.5).then(() => { S.street?.go({ center: [p.lng, p.lat], zoom: 17.5 }); refresh(); }); } }));
}
addEventListener('hashchange', go);
$('#place').addEventListener('change', (e) => { S.me = null; if (S.sort === 'nearest') S.sort = 'ending_soon'; pick(e.target.value === '' ? null : Number(e.target.value)); });
$('#lang').addEventListener('click', () => { lang = lang === 'ar' ? 'en' : 'ar'; keep('lang', lang); spread(() => { frame(); S.street?.look(sight()); }); if (S.street) setTimeout(refresh, 400); });
$('#who').addEventListener('click', account); $('#near').addEventListener('click', here); $('#toStreets').addEventListener('click', () => toStreets());
$('#wide').addEventListener('click', () => { S.me = null; if (S.sort === 'nearest') S.sort = 'ending_soon'; pick(null); if (S.street) { toCountry(); frame(); } });
$('#zoom').addEventListener('click', (e) => { const z = e.target.closest('[data-z]')?.dataset.z; if (!z) return; if (z === '0') S.street.tilt(); else S.street.map.zoomTo(S.street.map.getZoom() + Number(z)); });
const again = () => { frame(); load(); refresh(); };
$('#filters').addEventListener('click', (e) => { const b = e.target.closest('[data-type]'); if (b) { S.type = b.dataset.type; again(); } });
$('#filters').addEventListener('submit', (e) => { e.preventDefault(); S.q = $('#q').value.trim(); load(); refresh(); });
$('#cat').addEventListener('change', (e) => { S.cat = e.target.value; again(); }); $('#sort').addEventListener('change', (e) => { S.sort = e.target.value; load(); });
let typed = 0; $('#q').addEventListener('input', (e) => { clearTimeout(typed); typed = setTimeout(() => { S.q = e.target.value.trim(); load(); refresh(); }, 350); });
$('#everywhere').addEventListener('click', () => { S.type = S.cat = S.q = ''; $('#q').value = ''; S.me = null; if (S.sort === 'nearest') S.sort = 'ending_soon'; pick(null); }); $('#more').addEventListener('click', () => load(true));
addEventListener('theme', () => S.street?.look(sight())); Light($('#wall')); onSession(() => frame());
// The picture of the pressed card grows into the offer.
document.addEventListener('click', (e) => { const c = e.target.closest('a.card'); if (!c || e.metaKey || e.ctrlKey || !document.startViewTransition || matchMedia('(prefers-reduced-motion: reduce)').matches) return; e.preventDefault(); const img = $('img', c); img.style.viewTransitionName = 'food'; const t0 = document.startViewTransition(async () => { img.style.viewTransitionName = ''; history.pushState(null, '', c.getAttribute('href')); await offer(c.dataset.id); }); t0.finished.catch(() => {}); });

frame(); load(); go();
get('/public/map').then((m) => country.set({ counts: Object.fromEntries(m.items.map((i) => [i.governorate, i.offers])) })).catch(() => {});
get('/config').then((c) => { S.config = c; }).catch(() => {});
get('/governorates').then((l) => { S.centres = Object.fromEntries(l.map((g) => [g.code, g.center])); }).catch(() => {});
get('/categories').then((l) => { S.cats = l; frame(); }).catch(() => {});
