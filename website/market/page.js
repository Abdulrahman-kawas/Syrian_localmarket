// The offers page. Anybody looks around; price, place, giver and reserving come after signing in.
import { get, post, put, user, onSession, demo } from './api.js';
import { signing } from './door.js';
import { CODES } from './words.js';
import { $, $$, h, t, lang, setLang, keep, dark, mine as named, many, money, far, when, day, isoDay, area, whereabouts, coloured, pic, card, lessBy, addressLine, beside, bell, root, wrong } from './ui.js';
import { amount, digits, howMuch, per, word } from './units.js';
import * as live from './live.js';

let gov = Math.min(13, Math.max(0, Number(keep('gov')) || 0));
const S = { all: keep('offers.all') === 'yes', type: '', cat: '', q: '', sort: 'ending_soon', most: null, hint: '', me: null, ids: null, shop: null, own: new Set(), items: [], held: [], next: null, total: 0, unread: 0, cats: [], config: null, street: null, counts: {} };
export { wrong };

// ---------- the frame: language, colours, header
function frame() {
  root.lang = lang; root.dir = lang === 'ar' ? 'rtl' : 'ltr'; coloured(root, gov); showMode(); document.title = `${t('title')} · ${t('name')}`;
  for (const e of $$('[data-t]')) e.textContent = t(e.dataset.t); for (const e of $$('[data-label]')) e.setAttribute('aria-label', t(e.dataset.label)); for (const e of $$('[data-hint]')) { e.placeholder = t(e.dataset.hint); e.setAttribute('aria-label', t(e.dataset.hint)); }
  $('#lang').lang = t('otherLang'); $('#demo').hidden = !demo; $('#h1').textContent = S.all ? t('h1') : `${named(GOVS[gov])}: ${t('h1')}`; if (S.shop) $('#h1').textContent = S.shop.name ? t('shopAll', { n: S.shop.name }) : t('title');
  $('#place').replaceChildren(h('option', { value: '' }, t('all')), ...GOVS.map((g, i) => h('option', { value: i }, named(g)))); $('#place').value = S.all ? '' : gov;
  $('#cat').replaceChildren(h('option', { value: '' }, t('cats')), ...S.cats.map((c) => h('option', { value: c.slug }, c[`name_${lang}`]))); $('#cat').value = S.cat;
  $('#sort').replaceChildren(...['ending_soon', ...(S.me ? ['nearest'] : []), 'discount', 'newest'].map((k) => h('option', { value: k }, t(k)))); $('#sort').value = S.sort; $('#most').hidden = !S.most; $('#most').replaceChildren(...(S.most ? [t('mostIs', { n: money(S.most) }), h('i', { 'aria-hidden': 'true' }, '×')] : [])); $('#most').setAttribute('aria-label', S.most ? t('mostOff', { n: money(S.most) }) : '');
  for (const b of $$('[data-type]')) b.setAttribute('aria-pressed', b.dataset.type === S.type);
  const u = user(); const who = $('#who'); who.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4.5 20.5c.8-4 3.7-6 7.5-6s6.7 2 7.5 6"/></svg><span></span>'; who.lastChild.textContent = u ? u.first_name : t('enter'); who.classList.toggle('in', !!u); root.classList.toggle('signed', !!u); who.setAttribute('aria-label', who.lastChild.textContent); rings(); $('#q').hidden = $('#sort').hidden = !u;
  $('#flip').textContent = t(root.classList.contains('onmap') ? 'showList' : 'showMap'); cards();
}
const WHOLE = { center: [38.7, 34.9], zoom: 5.9 };
const pick = (i) => {  // i: a governorate, or null for the whole country
  S.all = i === null; keep('offers.all', S.all ? 'yes' : 'no'); if (i !== null) { gov = i; keep('gov', i); } S.ids = S.shop = null; frame();
  S.street?.go(S.all ? WHOLE : { center: [centre().lng, centre().lat], zoom: S.closeUp }); load();
};

// ---------- the list
const NEAR = 25;  // kilometres
let turn = 0;
/** hint: a word above the list, until something else is looked for. */
async function load(more = false, hint = '') {
  const mine = ++turn, u = user(); if (!more) S.hint = hint; if (!more) root.classList.add('busy'); if (!more && !S.items.length) cards();
  try {
    if (u) {
      const page = await get('/listings', S.ids ? { ids: S.ids.join(',') } : S.shop ? { provider_id: S.shop.id, everywhere: true, offer_type: S.type, category: S.cat, q: S.q.length > 1 ? S.q : null, sort: 'ending_soon', limit: 20, cursor: more ? S.next : null } : { governorate: S.me || S.all ? null : CODES[gov], everywhere: S.all && !S.me ? true : null, offer_type: S.type, category: S.cat, q: S.q.length > 1 ? S.q : null, max_price: S.most, sort: S.sort, lat: S.me?.lat, lng: S.me?.lng, radius_km: S.me ? NEAR : null, limit: 20, cursor: more ? S.next : null });
      if (mine !== turn) return; S.items = more ? [...S.items, ...page.items] : page.items; S.next = page.has_more ? page.next_cursor : null; S.total = null; if (S.shop && !S.shop.name && page.items[0]) { S.shop.name = page.items[0].provider.name; frame(); } if (!more) held(mine);
    } else {
      const page = await get('/public/offers', { governorate: S.all ? null : CODES[gov], offer_type: S.type, category: S.cat, limit: 24 });
      if (mine !== turn) return; S.items = page.items; S.total = page.total; S.next = null; S.held = [];
    }
    S.failed = null;
  } catch (e) { if (mine !== turn) return; S.failed = e; if (!more) S.items = []; }
  root.classList.remove('busy'); cards(more);
}
// Reserved right now, in the same place and of the same kind: somebody may wait for them (line.js).
async function held(mine) {
  const { items } = S.ids || S.shop ? { items: [] } : await get('/listings', { held: true, governorate: S.me || S.all ? null : CODES[gov], everywhere: S.all && !S.me ? true : null, offer_type: S.type, category: S.cat, q: S.q.length > 1 ? S.q : null, max_price: S.most, lat: S.me?.lat, lng: S.me?.lng, radius_km: S.me ? NEAR : null, limit: 8 }).catch(() => ({ items: [] }));
  if (mine === turn) { S.held = items; cards(true); }
}
function cards(more = false) {
  const list = $('#cards'), had = more ? list.querySelectorAll('.card').length : 0, busy = root.classList.contains('busy'), signed = !!user(); if (!more) list.replaceChildren(); list.append(...S.items.slice(had).map((o, i) => card(o, { i: had + i, signed })));
  // Nearest first goes on beyond what is near: it is said where that begins.
  const beyond = S.me && S.sort === 'nearest' && !S.ids && !S.shop ? S.items.findIndex((o) => o.distance_m > NEAR * 1000) : -1; if (beyond >= 0 && !list.querySelector('.beyond')) list.querySelectorAll('.card')[beyond]?.closest('li').before(h('li.beyond', null, t(beyond ? 'beyond' : 'onlyFar', { n: NEAR })));
  if (busy && !S.items.length) list.append(...Array.from({ length: 6 }, () => h('li.wait', { 'aria-hidden': 'true' })));
  const none = !S.items.length && !S.failed && !busy; $('#none').hidden = !none; $('#everywhere').hidden = S.all && !S.type && !S.cat && !S.q && !S.most; $('#more').hidden = !S.next; $('#held').hidden = !S.held.length; $('#heldCards').replaceChildren(...S.held.map((o) => card(o, { i: 9, signed })));
  $('#say').replaceChildren(S.failed ? wrong(S.failed) : none || busy ? S.hint : signed ? (S.ids || S.shop ? h('button.link', { type: 'button', onclick: () => { S.ids = S.shop = null; home(); frame(); load(); } }, S.shop ? t('showAll') : `${t('only')} · ${t('showAll')}`) : S.hint) : S.total ? h('span', null, h('b', null, many(S.total)), '. ', t('gate')) : '');
  if (S.failed) $('#say').append(' ', h('button.link', { type: 'button', onclick: () => load() }, t('retry')));
}

// ---------- the streets
const sight = () => ({ gov, lang, dark: dark() });
const centre = () => S.centres?.[CODES[gov]] ?? { lat: 33.513, lng: 36.292 };
const note = (text) => { const n = $('#mapNote'); n.hidden = !text; n.textContent = text ?? ''; };
async function toStreets(at, zoom) {
  if (S.street) { if (at) S.street.go({ center: [at.lng, at.lat], zoom: zoom ?? 14.5 }); return S.street; }
  if (S.opening) { const m = await S.opening; if (at) m?.go({ center: [at.lng, at.lat], zoom: zoom ?? 14.5 }); return m; } note(t('loading'));
  return S.opening = (async () => {
    const { streetMap, zoomFor } = await import('./map.js'), box = $('#street'); S.closeUp = zoomFor(box);
    try { S.street = await streetMap(box, { tiles: S.config?.map?.tilejson_url, note: S.config?.map?.attribution, look: sight(), center: at ?? (S.all ? { lng: WHOLE.center[0], lat: WHOLE.center[1] } : centre()), zoom: zoom ?? (S.all ? WHOLE.zoom : S.closeUp), names: 14.4, on: { move: pins, pick: pressed, street: onStreet, slow: () => note(t('mapFail')) } }); note(''); }
    catch { note(t('mapFail')); }
    S.opening = null; return S.street;
  })();
}
// On a phone the list comes first, and one button turns to the map and back.
const wideScreen = matchMedia('(min-width: 1001px)');
const flip = (on) => { root.classList.toggle('onmap', on); $('#flip').textContent = t(on ? 'showList' : 'showMap'); if (on) { scrollTo(0, 0); toStreets().then(() => S.street?.map.resize()); } };
$('#flip').addEventListener('click', () => flip(!root.classList.contains('onmap')));
async function showOnMap(at, zoom) { if (!wideScreen.matches) flip(true); await toStreets(at, zoom); }
let shown = [], waiting = 0;
const pill = (look, text, mark, on) => [look, text, mark ? 1 : '', on ? 1 : ''].join('|');
function pins(box, zoom) {
  clearTimeout(waiting); waiting = setTimeout(async () => {
    const street = S.street; if (!street) return;
    if (zoom < 8) {  // from far away: how many offers in every governorate
      shown = CODES.filter((c) => S.counts[c] && S.centres?.[c]).map((c) => ({ kind: 'gov', gov: CODES.indexOf(c), ...S.centres[c], order: 200, image: pill('many', String(S.counts[c])) })); hot(null); note(''); return;
    }
    const q = box.map((v, i) => (i < 2 ? Math.floor(v * 1e4) : Math.ceil(v * 1e4)) / 1e4).join(','), close = box[2] - box[0] <= .1 && box[3] - box[1] <= .1;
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
  if (p.kind === 'gov') return pick(Number(p.gov));
  if (p.kind === 'many') { const [w, s, e, n] = JSON.parse(p.box); return S.street.map.fitBounds([[w, s], [e, n]], { padding: 60, maxZoom: 17 }); }
  if (p.kind === 'place') { const ids = p.ids.split(','); if (ids.length === 1) location.hash = `offer=${ids[0]}`; else { S.ids = ids; load(); if (!wideScreen.matches) flip(false); $('.side').scrollIntoView({ block: 'start' }); } return; }
  if (p.kind === 'shop') shopCard(JSON.parse(p.shop));
}
const route = (at) => `https://www.google.com/maps/dir/?api=1&destination=${at.lat},${at.lng}`;
const shopCard = (s) => { const say = h('p.fine', { role: 'status' }); open([h('h2', null, s.name), h('p.by', null, t(`shopKinds.${s.kind}`) ?? '', ' · ', s.verified ? h('span.mark.ok', null, `${t('verified')} ✓`) : t('unverified')), h('p', null, addressLine(s.address)), s.live_offers === 0 ? h('p.fine', null, t('noOffers')) : null, tell(s, say), say, h('p.row', null, h('a.btn', { href: route(s), target: '_blank', rel: 'noopener' }, t('visit')), s.live_offers === 0 ? null : user() ? h('a.btn.line', { href: `#shop=${s.id}`, onclick: () => sheet.close() }, t('see')) : h('button.btn.line', { type: 'button', onclick: () => door() }, t('see')), s.verified ? h('button.btn.line', { type: 'button', onclick: () => paid((m, at) => m.ask(at, { shop: s, back: () => shopCard(s) })) }, t('paidFor')) : null)]); };
/** «Tell me», for shops only, never for a home and not for my own. */
const tell = (s, say) => { if (!user() || !s.id || s.kind === 'individual' || S.own.has(s.id)) return null; const at = h('span.tell-at'); import('./alerts.js').then((m) => at.append(m.button(s, say))); return at; };
async function onStreet(label, name, at) {
  S.street.colourStreet(name); open([h('h2', null, t('shopsOn', { s: label })), h('p.fine', null, t('loading'))]);
  const { items } = await get('/shops/on-street', { street: label, lat: at.lat, lng: at.lng }).catch(() => ({ items: [] }));
  open([h('h2', null, t('shopsOn', { s: label })), items.length ? h('ul.plainlist', null, items.map((s) => h('li', null, h('button.rowbtn', { type: 'button', onclick: () => { S.street.go({ center: [s.lng, s.lat], zoom: 17.5 }); shopCard(s); } }, h('b', null, s.name), h('span', null, s.address?.building ? `${t('building')} ${s.address.building}` : t(`shopKinds.${s.kind}`)))))) : h('p', null, t('noShops'))]);
}
/** From now on the list is the one around me. Answers with what stood in the way, or with nothing. */
async function around() {
  const coords = await new Promise((ok) => navigator.geolocation ? navigator.geolocation.getCurrentPosition((p) => ok(p.coords), () => ok(null), { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 }) : ok(null)); if (!coords) return t('noPlace');
  const at = { lat: Math.round(coords.latitude * 1e5) / 1e5, lng: Math.round(coords.longitude * 1e5) / 1e5 }; let c;
  try { c = await get('/geo/coverage', at); } catch (e) { return wrong(e); }
  if (!c.supported) { const name = c[`country_name_${lang}`]; return name ? t('away', { c: name }) : t('sea'); }
  S.me = at; S.sort = 'nearest'; S.all = false; const i = CODES.indexOf(c.governorate); if (i >= 0) { gov = i; keep('gov', i); keep('offers.all', 'no'); } return '';
}
async function here() {
  note(t('locating')); const why = await around(); note(why); if (why) return;
  frame(); load(); await showOnMap(S.me, 14.6); refresh();
}
/** What somebody asked for in their own words (ask.js), as filters that stand there to be changed. */
export async function found({ q, category, offer_type: type, governorate, near, max_price: most, sort }) {
  onShut = null; if (sheet.open) sheet.close(); home(); flip(false); scrollTo(0, 0); root.classList.add('busy'); cards();
  Object.assign(S, { ids: null, shop: null, me: null, type: type ?? '', cat: category ?? '', q: q ?? '', most, sort: sort && sort !== 'nearest' ? sort : 'ending_soon' }); $('#q').value = S.q; let hint = '';
  if (near || (sort === 'nearest' && !governorate)) { const order = S.sort; $('#say').textContent = t('locating'); hint = await around(); if (!hint && sort && sort !== 'nearest') S.sort = order; }
  else if (governorate) { gov = CODES.indexOf(governorate); keep('gov', gov); S.all = false; keep('offers.all', 'no'); }
  frame(); await load(false, hint);
  // Nothing of that name: whatever there is of its kind.
  if (!S.items.length && !S.failed && S.q && S.cat) { const kind = S.cats.find((c) => c.slug === S.cat)?.[`name_${lang}`] ?? ''; S.q = $('#q').value = ''; await load(false, t('askLess', { q, c: kind })); }
  if (S.street) { S.street.go(S.me ? { center: [S.me.lng, S.me.lat], zoom: 14.6 } : S.all ? WHOLE : { center: [centre().lng, centre().lat], zoom: S.closeUp }); refresh(); }
}

// ---------- one dialog for everything
const sheet = $('#sheet'); let onShut = null, onGone = null, tick = 0;
const gone = () => { const f = onGone; onGone = null; f?.(); };
/** shut: when the dialog is closed. gone: also when something else takes its place. */
export function open(kids, { name = '', shut = null, left = null } = {}) {
  clearInterval(tick); gone(); onShut = shut; onGone = left; sheet.className = name; sheet.replaceChildren(h('button.x', { type: 'button', 'aria-label': t('close'), onclick: () => sheet.close() }, '×'), h('div.in', null, kids));
  const title = $('h2', sheet); if (title) { title.id = 'sheetTitle'; sheet.setAttribute('aria-labelledby', 'sheetTitle'); } if (!sheet.open) sheet.showModal(); return sheet;
}
// The word of closing comes a moment later. By then something new may stand there, and it must not lose its place.
sheet.addEventListener('close', () => { if (sheet.open) return; clearInterval(tick); gone(); clearTimeout(watch); S.street?.colourStreet(null); const f = onShut; onShut = null; f?.(); });
sheet.addEventListener('click', (e) => { if (e.target === sheet) sheet.close(); });
const home = () => { if (location.hash) history.replaceState(null, '', location.pathname + location.search); };
const oops = (at, e) => { at.textContent = wrong(e); at.classList.add('bad'); };

// ---------- signing in: door.js, here in the dialog
export function door(after = null) {
  signing({ config: () => S.config, show: (kids) => open([...kids, h('p.row', null, h('a.link', { href: 'account.html#new' }, t('firstTime')))], { name: 'door' }), done: (u) => { sheet.close(); frame(); load(); refresh(); fresh(); after?.(u); } });
}

// ---------- one offer
async function offer(id) {
  if (!user()) {
    const o = S.items.find((x) => x.id === id) ?? await get(`/public/offers/${id}`).catch((e) => { open([h('h2', null, t('title')), h('p', null, wrong(e))], { shut: home }); });
    if (!o) return; open([h('div.pair', null, pic(o), h('div', null, h('h2', null, o.title), h('p.by', null, area(o.area)), h('p.cost', null, o.offer_type === 'free' ? h('strong', null, t('free')) : lessBy(o)), h('p', null, o.expiry_date ? t('good', { d: day(o.expiry_date, true) }) : t('till', { t: when(o.pickup_end) })), h('p.sub', null, t('gate')), h('button.btn.wide', { type: 'button', onclick: () => door(() => { location.hash = `offer=${id}`; offer(id); }) }, t('inH'))))], { name: 'dish', shut: home });
    const i = CODES.indexOf(o.governorate); if (i >= 0) coloured(sheet, i); return;
  }
  const here = () => location.hash === `#offer=${id}`;  // pressed something else while it was on its way
  let o; try { o = await get(`/listings/${id}`, S.me ?? {}); if (!here()) return; } catch (e) { if (here()) open([h('h2', null, t('title')), h('p', null, wrong(e))], { shut: home }); return; }
  const queue = o.line && !o.is_mine && !o.my_claim ? (await import('./line.js')).place(o, () => { offer(id); load(); }) : null;
  const say = h('p.fine', { role: 'status' }), heard = h('p.fine', { role: 'status' }), once = crypto.randomUUID(), free = o.offer_type === 'free', most = free ? 1 : Math.min(o.max_per_person ?? 1e4, o.quantity_available ?? 1),  // without a limit: as much as there is
    ships = S.config?.features?.shipping === true && !demo, ship = o.carriers?.length || !ships || o.is_mine ? await import('./ship.js') : null, soon_ = !ships && !o.paid_forward && o.category !== 'cooked' && !o.cooked_at,
    ways = [...(o.delivery?.pickup === false ? [] : ['pickup']), ...(o.delivery ? ['delivery'] : []), ...(o.carriers?.length ? ['ship'] : [])], fee = Number(o.delivery?.fee ?? 0), LABEL = { pickup: 'pickup', delivery: 'deliver', ship: 'shipAs' };
  let n = 1, way = ways[0]; const unit = o.unit_label, typed = most > 9 ? h('input', { inputMode: 'numeric', autocomplete: 'off', dir: 'ltr', maxLength: 4, 'aria-label': t('amount'), value: '1', onfocus: (e) => e.target.select(), oninput: (e) => { n = Math.max(1, Math.min(most, Math.floor(digits(e.target.value)) || 1)); add(true); }, onblur: () => { typed.value = n; } }) : null, count = h('b', null, typed ? word(1, unit) : amount(1, unit)), total = h('strong', null, o.price ? money(o.price) : t('free')), sum = h('p.sum', { role: 'status' });
  const add = (typing) => { if (typed && typing !== true) typed.value = n; const all = Number(o.price ?? 0) * n + (way === 'delivery' ? fee : 0); count.textContent = typed ? word(n, unit) : amount(n, unit); sum.replaceChildren(h('span', null, t('sum')), h('b', null, all ? money(all) : t('free'))); sum.hidden = !all || (n === 1 && way !== 'delivery'); where.hidden = way !== 'delivery'; if (parcel) { parcel.el.hidden = way !== 'ship'; parcel.pays(all); } pays.textContent = t(way === 'delivery' ? 'payDoor' : 'pay'); pays.hidden = !all || way === 'ship'; };
  const step = (d) => { n = Math.max(1, Math.min(most, n + d)); add(); }, saved = JSON.parse(keep('address') ?? '{}');
  const input = (name, label, set) => h('label.field', null, h('span', null, label), h('input', { name, maxLength: 80, value: saved[name] ?? '', ...set }));
  const where = h('div.fields', { hidden: true }, input('street', t('street'), { autocomplete: 'address-line1' }), h('div.two', null, input('building', t('building')), input('floor', t('floor'))), input('landmark', t('landmark'), { placeholder: t('landmarkEg') }), input('phone', t('yourPhone'), { type: 'tel', dir: 'ltr', autocomplete: 'tel', maxLength: 20 }), h('p.fine', null, t('phoneWhy'))), pays = h('p.fine'), parcel = o.carriers?.length ? ship.to(o.governorate, o.carriers) : null;
  const choose = ways.length > 1 || ways[0] === 'delivery' || soon_ ? h('fieldset.choose', null, h('legend', null, t('how')), ways.map((w) => h('label', null, h('input', { type: 'radio', name: 'way', value: w, checked: w === way, onchange: () => { way = w; add(); } }), h('span', null, t(LABEL[w])), w === 'delivery' ? h('small', null, fee ? t('fee', { n: money(fee) }) : t('feeFree')) : null)), soon_ ? ship.locked('radio', t('shipAs')) : null) : null;
  const take = h('button.btn.wide', { type: 'submit' }, t(free ? 'takeFree' : 'take'));
  async function reserve(e) {
    e.preventDefault(); say.classList.remove('bad'); say.textContent = ''; const f = e.target.elements, v = (k) => f[k].value.trim() || null; let to = {};
    if (way === 'delivery') { const a = { street: v('street'), building: v('building'), floor: v('floor'), landmark: v('landmark') }, phone = v('phone'); if (!(a.street || a.landmark) || !phone) { say.textContent = t('needAddr'); say.classList.add('bad'); f[a.street || a.landmark ? 'phone' : 'street'].focus(); return; } keep('address', JSON.stringify({ ...a, phone })); to = { delivery: { address: a, phone } }; }
    if (way === 'ship') { const r = parcel.read(); if (r.missing) { say.textContent = r.missing; say.classList.add('bad'); return; } to = { shipping: r.value }; }
    take.disabled = true; try { const c = await post('/claims', { listing_id: o.id, quantity: n, ...to }, { once }); location.hash = `claim=${c.id}`; } catch (x) { take.disabled = false; oops(say, x); }
  }
  const home_ = o.provider.kind === 'individual', third = o.pickup_place === 'third', keeper = o.keeper ? (await import('./keep.js')).box(o) : null, trust = o.trust ?? {}, line = (k, ...v) => v.some(Boolean) ? h('div', null, h('dt', null, k), h('dd', null, ...v)) : null;
  open([h('div.pair', null, pic(o), h('div', null, h('h2', null, o.title),
    h('p.cost', null, total, o.price && per(unit) ? h('small', null, per(unit)) : null, o.original_price && o.price ? h('s', null, money(o.original_price)) : null, o.price ? lessBy(o) : null),
    h('p.by', null, h('b', null, o.provider.name ?? t('house')), ' ', trust.verified ? h('i.ok', { title: t('verified') }, '✓') : null, ' ', trust.deals ? t('deals', { n: trust.deals, p: trust.people }) : t('firstDeal')), o.is_mine ? null : tell(o.provider, heard), heard,
    o.paid_forward ? h('p.sub', null, t('paidIs')) : null, o.description ? h('p', null, o.description) : null,
    h('dl.facts', null, line(t(o.expiry_class ?? 'best_before') ?? t('best_before'), o.expiry_date && day(o.expiry_date, true)), line(t('cookedOn'), o.cooked_at && when(o.cooked_at)), line(t('when'), `${t('from', { t: when(o.pickup_start) })} ${t('till', { t: when(o.pickup_end) })}`), line(t('left'), o.quantity_available > 1 && amount(o.quantity_available, unit)), line(t('where'), third || home_ ? `${whereabouts(o)}. ${t(third ? 'whereKept' : 'whereHome')}` : [whereabouts({ ...o, street: null }), addressLine(o.address) || o.address_note].filter(Boolean).join(t('comma')), o.location?.exact ? h('button.link', { type: 'button', onclick: async () => { sheet.close(); await showOnMap(o.location, 17); } }, t('map')) : null),
      line(t('phone'), o.phone && h('a', { href: `tel:${o.phone}`, dir: 'ltr' }, o.phone)), line(t('callMe'), o.contact_phone && h('span', null, h('bdi', { dir: 'ltr' }, o.contact_phone), h('small', null, ` ${t('callMeWho')}`))), line(t('contains'), (o.contains ?? []).map((c) => t(`foods.${c}`)).join(t('comma'))), line(t('store'), o.storage_note)),
    o.is_mine ? h('div', null, h('p.sub', null, t('mineIs')), keeper, ships && o.carrier_ids && !o.paid_forward ? ship.own(o, isoDay()) : null) : o.my_claim ? h('a.btn.wide', { href: `#claim=${o.my_claim.id}` }, t('openHeld')) : queue ?? (o.claim_block ? h('p.sub', null, wrong({ code: o.claim_block.code ?? o.claim_block, details: o.claim_block })) : h('form.take', { onsubmit: reserve }, free ? h('p.fine', null, howMuch(1, unit) ? t('eachOne', { u: amount(1, unit) }) : t('portion')) : null, !free && most > 1 ? h('p.count', null, h('span', null, t('amount')), h('button', { type: 'button', 'aria-label': t('less'), onclick: () => step(-1) }, '−'), typed, count, h('button', { type: 'button', 'aria-label': t('plus'), onclick: () => step(1) }, '+')) : null, choose, where, parcel?.el ?? null, sum, take, pays)),
    o.is_mine && (o.line || o.live_claims) ? h('a.btn.line.wide', { href: `#who=${o.id}` }, t('who')) : null,
    !o.is_mine && o.price && o.provider.verified && !home_ ? h('button.btn.line.wide', { type: 'button', onclick: () => paid((m, at) => m.ask(at, { offer: o, back: () => offer(id) })) }, t('paidFor')) : null,
    say, h('p.row', null, o.is_mine || home_ ? null : h('button.link', { type: 'button', onclick: () => talk({ listing_id: o.id }, o.title, () => offer(id)) }, t('chat')), h('button.link', { type: 'button', onclick: async (e) => { try { await navigator.clipboard.writeText(location.href); e.target.textContent = t('copied'); } catch { /* no clipboard here: the address bar has it */ } } }, t('share')))))], { name: 'dish', shut: home });
  add(); const i = CODES.indexOf(o.governorate); if (i >= 0) coloured(sheet, i);
  // Somebody who waits sees their turn come, without pressing anything.
  clearTimeout(watch); if (queue) watch = setTimeout(async function look() { if (!queue.isConnected || !sheet.open) return; const n = document.visibilityState === 'visible' ? await get(`/listings/${id}`, S.me ?? {}).catch(() => null) : null; if (!queue.isConnected || !sheet.open) return; if (n && (n.my_claim || JSON.stringify(n.line) !== JSON.stringify(o.line))) { if (n.my_claim) { location.hash = `claim=${n.my_claim.id}`; fresh(); } else offer(id); return; } watch = setTimeout(look, demo ? 5000 : 20000); }, demo ? 5000 : 20000);
}

// ---------- talking: talk.js. about: an offer, something reserved, or somebody in line; `about.id`: a conversation there is already
export const talk = (about, title, back, how) => import('./talk.js').then((m) => m.talk({ home, fresh }, about, title, back, how));

// ---------- paid for somebody else: paid.js
const paid = (run) => import('./paid.js').then((m) => run(m, { S, home, done() { load(); refresh(); } }));

// ---------- my own offers, and who asked for them
export function request(c, back = offers) {
  const say = h('p.fine', { role: 'status' }), li = h('li.ask'), d = c.delivery, person = c.counterparty, tel = d?.phone ?? person.phone, act = (what, body) => async (e) => { e.preventDefault(); say.className = 'fine'; say.textContent = ''; const b = e.submitter ?? e.target; b.disabled = true; try { const n = await post(`/claims/${c.id}/${what}`, body?.() ?? {}); n.state === 'completed' ? li.replaceChildren(h('p', null, t('doneGiven')), n.invoice ? h('p.row', null, h('a.link', { href: `#bill=${n.invoice.id}` }, t(`billSee.${n.invoice.document}`))) : '') : n.state === 'reserved' ? li.replaceWith(request(n, back)) : li.remove(); refresh(); } catch (x) { b.disabled = false; oops(say, x); } };
  const number = h('input', { inputMode: 'numeric', dir: 'ltr', required: true, minLength: 4, maxLength: 7, autocomplete: 'off', placeholder: '0000' });
  const proof = () => { const n = number.value.replace(/\s/g, ''); return { client_event_id: crypto.randomUUID(), occurred_at: new Date().toISOString().slice(0, 19) + 'Z', ...(n.length > 4 ? { method: 'pickup_code', code: n } : { method: 'live_type', number: n }) }; };
  li.append(h('p', null, h('b', null, h('bdi', null, person.first_name ?? '')), ' · ', h('bdi', null, c.listing.title), howMuch(c.quantity, c.listing.unit_label) ? ` · ${howMuch(c.quantity, c.listing.unit_label)}` : '', ' · ', c.total_price ? money(c.total_price) : t('free')),
    h('p.sub', null, c.shipping ? t('shipBy', { n: `\u2068${c.shipping.carrier[`name_${lang}`]}\u2069` }) : d ? h('span', null, `${t('bringTo')} `, addressLine(d.address)) : t('comes'), c.state === 'reserved' && c.hold_expires_at && !c.shipping ? ` · ${t('until', { t: when(c.hold_expires_at) })}` : '', tel && !c.shipping ? [' · ', h('a', { href: `tel:${tel}`, dir: 'ltr' }, tel)] : null), person.trust ? h('p.sub', null, person.trust.deals ? t('deals', { n: person.trust.deals, p: person.trust.people }) : t('firstDeal')) : null);
  const chat = () => h('p.row', null, h('button.link', { type: 'button', onclick: () => talk({ claim_id: c.id }, beside(person.first_name, c.listing.title), back, { giver: true }) }, t('write')));
  if (c.shipping) { const at = h('div'); li.append(at); import('./ship.js').then((m) => at.replaceChildren(...m.giver(c, act))); }
  if (c.state === 'awaiting_giver') li.append(h('p.row', null, h('button.btn', { type: 'button', onclick: act('accept') }, t('agree')), h('button.link', { type: 'button', onclick: act('decline') }, t('sorry'))));
  else if (c.shipping) li.append(chat()); else li.append(h('form.fields', { onsubmit: act('handover', proof) }, h('label.field', null, h('span', null, t('theirNumber')), h('span.say-it', null, number, h('button.btn', { type: 'submit' }, t('given'))))), chat());
  li.append(say); return li;
}
async function offers() {
  if (!user()) return door(() => offers()); const box = h('div', null, h('p.fine', null, t('loading')));
  open([h('h2', null, t('myOffers')), box, h('a.btn.wide', { href: '#sell' }, t('sellIt')), h('p.row', null, h('a.link', { href: '#chats' }, t('chatsH')))], { shut: home });
  const stop = (o) => async (e) => { e.target.disabled = true; try { await put(`/listings/${o.id}`, 'DELETE'); } catch (x) { return e.target.replaceWith(h('span.bad', null, wrong(x))); } offers(); load(); refresh(); };
  try { const [{ items }, asked] = await Promise.all([get('/listings/mine', { state: 'live' }), get('/claims', { role: 'giver', state: 'open' }).catch(() => ({ items: [] }))]); box.replaceChildren(...(asked.items.length ? [h('h3', null, t('asks')), h('ul.plainlist', null, asked.items.map((c) => request(c))), h('h3', null, t('myOffers'))] : []), items.length ? h('ul.plainlist', null, items.map((o) => h('li.own', null, h('a.rowbtn', { href: `#offer=${o.id}` }, h('span.mini', null, pic(o)), h('b', null, o.title), h('span', null, o.price ? money(o.price) : t('free'))), o.paid_forward ? h('a.link', { href: '#paid=shop' }, t('paidTag')) : h('button.link', { type: 'button', onclick: stop(o) }, t('stopIt')), o.live_claims || o.waiting ? h('a.link.counts', { href: `#who=${o.id}` }, [o.live_claims ? t('ownHeld', { n: o.live_claims }) : '', o.waiting ? t('ownLine', { n: o.waiting }) : ''].filter(Boolean).join(' · ')) : null))) : h('p.sub', null, t('noOffers2'))); } catch (e) { box.replaceChildren(h('p', null, wrong(e))); }
}

// ---------- my pickups, and the number that is shown at the door
async function mine(state = 'open') {
  if (!user()) return door(() => mine()); const tabs = h('div.seg', { role: 'group' }, ['open', 'closed'].map((k) => h('button', { type: 'button', 'aria-pressed': k === state, onclick: () => mine(k) }, t(k)))), box = h('div', null, h('p.fine', null, t('loading')));
  open([h('h2', null, t('mineH')), tabs, box, h('p.row', null, h('a.link', { href: '#bills' }, t('bills')), h('a.link', { href: '#chats' }, t('chatsH')))], { shut: home });
  try { const [{ items }, queue] = await Promise.all([get('/claims', { role: 'receiver', state, limit: 50 }), state === 'open' ? import('./line.js').then((m) => m.turns()).catch(() => []) : []]); box.replaceChildren(items.length || queue.length ? h('ul.plainlist', null, items.map((c) => h('li', null, h('a.rowbtn', { href: `#claim=${c.id}` }, h('span.mini', null, pic(c.listing)), h('b', null, c.listing.title), h('span', null, t(`states.${c.state}`)))))) : h('p.sub', null, t('noMine')), ...queue); } catch (e) { box.replaceChildren(h('p', null, wrong(e))); }
}
let watch = 0;
async function claim(id) {
  if (!user()) return door(() => claim(id)); let c; try { c = await get(`/claims/${id}`); } catch (e) { return open([h('h2', null, t('mineH')), h('p', null, wrong(e))], { shut: home }); }
  clearTimeout(watch); const back = h('a.link', { href: '#mine' }, t('mineH')), kit = c.proof_kit, place = c.pickup, say = h('p.fine', { role: 'status' });
  const stop = h('button.link', { type: 'button', onclick: () => { stop.replaceWith(h('span.row', null, t('sure'), h('button.link', { type: 'button', onclick: async () => { try { await post(`/claims/${id}/cancel`); } catch (e) { return oops(say, e); } claim(id); load(); refresh(); } }, t('yes')), h('button.link', { type: 'button', onclick: () => claim(id) }, t('no')))); } }, t('cancel'));
  // With a shipping company nobody stands at the door: another page, and it looks by itself whether something has changed.
  if (c.shipping && c.role === 'giver') return open([h('h2', null, c.listing.title), h('ul.plainlist', null, request(c, () => claim(id))), h('p.row', null, h('a.link', { href: '#offers' }, t('myOffers')))], { shut: home });
  if (c.shipping && (c.state !== 'completed' || c.handover?.needs_my_confirmation || c.handover?.disputed_at)) {
    const write = h('button.link', { type: 'button', onclick: () => talk({ claim_id: id }, c.listing.title, () => claim(id)) }, t('chat')), now = (x) => [x.state, x.shipping?.sent_at, x.shipping?.ref, x.shipping?.carrier.id].join();
    (await import('./ship.js')).page(c, { stop, back, say, home, write, again: (moved) => { claim(id); if (moved) { load(); refresh(); } }, late: () => clearTimeout(watch) });
    if (c.state === 'awaiting_giver' || c.state === 'reserved') watch = setTimeout(async function look() { const here = () => sheet.open && back.isConnected && location.hash.includes(id); if (!here()) return; const n = document.visibilityState === 'visible' ? await get(`/claims/${id}`).catch(() => null) : null; if (!here()) return; if (n && now(n) !== now(c)) return claim(id); watch = setTimeout(look, 20000); }, 20000); return;
  }
  if (c.state === 'completed') return open([h('div.done', null, h('span.big-pic', null, pic(c.listing)), h('h2', null, t('doneH')), h('p', { dir: 'auto' }, t('doneP', { n: c.record_no })), c.invoice ? h('p', null, h('a.btn.line', { href: `#bill=${c.invoice.id}` }, t(`billSee.${c.invoice.document}`))) : null, back)], { shut: home, name: 'won' });
  if (c.state === 'awaiting_giver') { open([h('h2', null, t('waitH')), h('p.sub', null, t(c.delivery ? 'waitD' : 'waitP', { t: when(c.accept_by) })), h('p', null, h('b', null, c.listing.title)), say, h('p.row', null, stop, back)], { shut: home }); watch = setTimeout(() => sheet.open && location.hash.includes(id) && claim(id), 8000); return; }
  if (c.state !== 'reserved' || !kit) return open([h('h2', null, c.listing.title), h('p.sub', null, t(`states.${c.state}`)), back], { shut: home });
  const { keyOf, bytes, stepOf, numberAt, qrText } = await import('./proof.js'), qr = (await import('../vendor/qrcode.mjs')).default, key = await keyOf(bytes(kit.live_key)), token = bytes(kit.qr_token);
  const num = h('output.number', { dir: 'ltr' }), face = h('img', { alt: '', width: 96, height: 96 }), square = h('canvas', { width: 1, height: 1, role: 'img', 'aria-label': 'QR' }), ring = h('i.ring'); let ahead = new Date(c.server_time) - Date.now(), step = 0;
  open([h('h2', null, place?.keeper ? t('showTo', { n: place.keeper.name }) : t(c.delivery ? 'showDoor' : 'showH')), h('p.sub', null, t('showP')), h('div.proof', null, h('div.live', null, face, num, ring), square), h('p.paper', null, t('backup'), h('b', { dir: 'ltr' }, ` ${kit.pickup_code.slice(0, 3)} ${kit.pickup_code.slice(3)}`)), h('dl.facts', null, h('div', null, h('dt', null, c.listing.title), h('dd', null, howMuch(c.quantity, c.listing.unit_label) ? `${howMuch(c.quantity, c.listing.unit_label)} · ` : '', c.total_price ? money(c.total_price) : t('free'))), c.delivery ? h('div', null, h('dt', null, t('toYou')), h('dd', null, addressLine(c.delivery.address), '. ', t('payDoor'))) : h('div', null, h('dt', null, t('where')), h('dd', null, [place?.keeper ? t('at3', { n: place.keeper.name }) : c.provider?.name ?? c.counterparty?.first_name, addressLine(place?.address) || place?.address_note].filter(Boolean).join(t('comma')), ' ', place?.lat ? h('a.link', { href: route(place), target: '_blank', rel: 'noopener' }, t('route')) : null, [...new Set([place?.keeper?.phone, place?.phone, c.counterparty?.phone])].filter(Boolean).map((n) => h('a.tel', { href: `tel:${n}`, dir: 'ltr' }, n))))), h('p.fine', null, t('until', { t: when(c.hold_expires_at) })), say, h('p.row', null, h('button.link', { type: 'button', onclick: () => talk({ claim_id: id }, c.listing.title, () => claim(id)) }, t('chat')), stop, back)], { shut: home, name: 'show' });
  async function paint(s) {
    if (s === step) return; step = s; const n = await numberAt(key, s); num.textContent = n; face.src = `img/pic_${n[0]}.webp`; num.classList.remove('new'); void num.offsetWidth; num.classList.add('new');
    const code = qr(8, 'M'); code.addData(await qrText(token, key, s), 'Alphanumeric'); code.make(); const m = code.getModuleCount(), k = 5, q = 4, pen = square.getContext('2d'); square.width = square.height = (m + 2 * q) * k; pen.fillStyle = '#fff'; pen.fillRect(0, 0, square.width, square.width); pen.fillStyle = '#14201F'; for (let y = 0; y < m; y++) for (let x = 0; x < m; x++) if (code.isDark(y, x)) pen.fillRect((x + q) * k, (y + q) * k, k, k);
  }
  const clock = () => { const ms = Date.now() + ahead; paint(stepOf(ms)); ring.style.setProperty('--left', 1 - ms % 60000 / 60000); }; clock(); tick = setInterval(clock, 500);
  const look = async () => { if (!sheet.open || !location.hash.includes(id)) return; if (document.visibilityState === 'visible') try { const p = await post(`/claims/${id}/presence`, { showing_step: step }); ahead = new Date(p.server_time) - Date.now(); say.textContent = ''; if (p.claim_state !== 'reserved') return claim(id); } catch (e) { if (e.code === 'OFFLINE') say.textContent = t('offline'); else if (e.status === 409 || e.status === 404) return claim(id); } watch = setTimeout(look, 4000); }; look();
}

// ---------- what happened meanwhile: the bell, with how much of it I have not seen (notices.js)
async function fresh() {
  const me = user() ? await get('/users/me').catch(() => null) : {}; if (!me) return; S.unread = me.unread_notices ?? 0; S.own = new Set((me.providers ?? []).map((p) => p.id)); rings();
}
function rings() {
  const b = $('#bell'), n = S.unread > 99 ? '99+' : S.unread; b.hidden = !user(); b.setAttribute('aria-label', S.unread ? t('bellN', { n }) : t('bell')); b.title = t('bell'); b.replaceChildren(...[bell(), S.unread ? h('b.dot', null, n) : null].filter(Boolean));
}
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible' && user()) fresh(); });
/** A word for somebody who is looking at something else on this page. Inside the dialog when one is open, because nothing outside it can be pressed then. */
let bar = null, gather = 0;
function call(head, body, to) {
  bar?.remove(); const mine = bar = h('div.word', { role: 'status' }, h('button', { type: 'button', onclick: () => { mine.remove(); to(); } }, h('b', null, head), h('span', null, body)), h('button.x', { type: 'button', 'aria-label': t('close'), onclick: () => mine.remove() }, '×'));
  (sheet.open ? sheet : $('#add').open ? $('#add') : document.body).append(mine); setTimeout(() => mine.remove(), 9000);
}
const soon = () => { clearTimeout(gather); gather = setTimeout(fresh, 800); };
live.on('message', ({ conversation_id: id, title, message: m }) => {
  soon(); if (m.mine || live.at() === id || location.hash === '#chats') return;
  call(h('bdi', null, m.sender_name), h('bdi', null, m.content), () => talk({ id }, beside(m.sender_name, title), () => { location.hash === '#chats' ? go() : location.hash = 'chats'; }));
});
// A message rings by itself, above. The line an offer has is looked after where it is shown.
live.on('notice', async ({ notice: n }) => {
  if (n.type === 'message_new') return soon(); S.unread++; rings(); if (location.hash === '#news') return go(); if (n.type === 'turn_ready' && location.hash === `#offer=${n.data.listing_id}`) return;
  const m = await import('./notices.js'), shop = n.type === 'shop_news'; call(shop ? t('newAt', { name: beside(n.data.name) }) : t('bell'), shop ? m.what(n) : m.text(n), () => m.go(n));
});
live.on('refresh', soon);

// ---------- addresses inside the page, and the start
function go() {
  const [k, v] = location.hash.slice(1).split('='); if (k === 'offer' && v) return offer(v); if (k === 'claim' && v) return claim(v); if (k === 'keep' && v) return import('./keep.js').then((m) => m.page({ home }, v)); if (k === 'mine') return mine(); if (k === 'offers') return offers(); if (k === 'chats' || (k === 'who' && v)) return (v ? import('./line.js').then((m) => m.people({ home }, v)) : import('./talk.js').then((m) => m.chats({ home, fresh }))); if (k === 'news') return import('./notices.js').then((m) => m.list({ home, seen: fresh })); if (k === 'help') return import('./ask.js').then((m) => m.page({ S, home }, v)); if (k === 'alerts') return import('./alerts.js').then((m) => m.page({ S, sight, centre, home })); if (k === 'shop' && v) return shopOnly(v); if (k === 'paid') return paid((m, at) => v && v !== 'shop' ? m.one(at, v) : m.all(at, v === 'shop' ? 'shop' : 'payer')); if (k === 'bills' || (k === 'bill' && v) || k === 'receipt') return import('./bills.js').then((m) => k === 'bill' ? m.one({ home }, v) : k === 'bills' ? m.all({ home }, v === 'sold' ? 'seller' : 'buyer') : m.check({ home }, v)); if (sheet.open && !k) sheet.close();
  if (k === 'add') return import('./shop.js').then((m) => m.addShop({ S, sight, centre, home, door, done(p) { if (S.afterShop) { const f = S.afterShop; S.afterShop = null; home(); return f(p); } home(); showOnMap(p, 17.5).then(refresh); } }));
  if (k === 'sell') return Promise.all([import('./sell.js'), ready]).then(([m]) => m.sell({ S, sight, centre, home, door, gov: CODES[gov], done() { load(); refresh(); } }));
}
/** Only what one shop offers. */
function shopOnly(id) {
  if (!user()) return door(() => { location.hash = `shop=${id}`; shopOnly(id); }); if (sheet.open) { onShut = null; sheet.close(); }
  S.shop = { id, name: null }; S.ids = null; S.items = []; frame(); load(); flip(false); $('.side').scrollIntoView({ block: 'start' });
}
addEventListener('hashchange', go);
$('#place').addEventListener('change', (e) => { S.me = null; if (S.sort === 'nearest') S.sort = 'ending_soon'; pick(e.target.value === '' ? null : Number(e.target.value)); });
$('#lang').addEventListener('click', () => { setLang(lang === 'ar' ? 'en' : 'ar'); spread(() => { frame(); S.street?.look(sight()); }); if (S.street) setTimeout(refresh, 400); });
$('#near').addEventListener('click', here); $('#most').addEventListener('click', () => { S.most = null; again(); });
$('#zoom').addEventListener('click', (e) => { const z = e.target.closest('[data-z]')?.dataset.z; if (z) S.street?.map.zoomTo(S.street.map.getZoom() + Number(z)); });
const again = () => { frame(); load(); refresh(); };
$('#filters').addEventListener('click', (e) => { const b = e.target.closest('[data-type]'); if (b) { S.type = b.dataset.type; again(); } });
$('#filters').addEventListener('submit', (e) => { e.preventDefault(); S.q = $('#q').value.trim(); load(); refresh(); });
$('#cat').addEventListener('change', (e) => { S.cat = e.target.value; again(); }); $('#sort').addEventListener('change', (e) => { S.sort = e.target.value; load(); });
let typed = 0; $('#q').addEventListener('input', (e) => { clearTimeout(typed); typed = setTimeout(() => { S.q = e.target.value.trim(); load(); refresh(); }, 350); });
$('#everywhere').addEventListener('click', () => { S.type = S.cat = S.q = ''; S.most = null; $('#q').value = ''; S.me = null; if (S.sort === 'nearest') S.sort = 'ending_soon'; pick(null); }); $('#more').addEventListener('click', () => load(true));
addEventListener('theme', () => S.street?.look(sight())); onSession(() => frame());
// The picture of the pressed card grows into the offer.
document.addEventListener('click', (e) => { const c = e.target.closest('a.card'); if (!c || e.metaKey || e.ctrlKey || !document.startViewTransition || matchMedia('(prefers-reduced-motion: reduce)').matches) return; e.preventDefault(); const img = $('img', c); img.style.viewTransitionName = 'food'; const t0 = document.startViewTransition(async () => { img.style.viewTransitionName = ''; history.pushState(null, '', c.getAttribute('href')); await offer(c.dataset.id); }); t0.finished.catch(() => {}); });

const ready = get('/config').then((c) => { S.config = c; }).catch(() => {});  // which buttons there are depends on it
frame(); load(); go(); if (user()) fresh(); live.start(); if (live.waiting()) import('./talk.js');  // what could not be sent before the page was closed
const first = [ready, get('/governorates').then((l) => { S.centres = Object.fromEntries(l.map((g) => [g.code, g.center])); }).catch(() => {})];
Promise.all(first).then(() => { if (wideScreen.matches) toStreets(); else wideScreen.addEventListener('change', (e) => e.matches && toStreets().then(() => S.street?.map.resize())); });
get('/public/map').then((m) => { S.counts = Object.fromEntries(m.items.map((i) => [i.governorate, i.offers])); refresh(); }).catch(() => {});
get('/categories').then((l) => { S.cats = l; frame(); }).catch(() => {});
