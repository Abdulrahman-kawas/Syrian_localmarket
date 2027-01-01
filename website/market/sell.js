// Your own offer: your photograph, your name for it, your price, your dates, your way of getting it to people.
// What is typed is kept until it is up, also while somebody signs in or puts their shop on the map in between.
import { get, post, user, upload, readPicture, demo } from './api.js';
import { $, $$, h, t, lang, day, when, isoDay, card, small, addressLine, wrong } from './ui.js';
import { digits, NAMES, per, unit, USUAL } from './units.js';
import { around, streetButtons } from './spot.js';
import { open } from './page.js';
import { choice, locked } from './ship.js';

const KEY = 'draft', DEFAULT = { title: '', photo: null, category: '', kind: 'sale', old: '', off: '', price: '', by: 'off', count: 1, unit: '', own: '', expires: '', from: '', to: '', shop: '', quarter: '', street: '', landmark: '', at: null, pickup: true, third: false, keeper: '', keeperPhone: '', bring: false, ship: false, carriers: null, fee: '', phone: '', about: '', cooked: '' };
const OFFS = [20, 30, 40, 50, 60, 70, 80, 90, 100], OWN = '+';  // ready sizes of a discount, all of it is a gift; OWN: a unit the giver types
const LONGEST = 29, AHEAD = 14;  // the server's limits: an offer lasts to the 30th day at most and starts within two weeks
const read = () => { try { return JSON.parse(sessionStorage.getItem(KEY)) ?? {}; } catch { return {}; } };
const phoned = (v) => String(v).replace(/[^\d٠-٩]/g, '').length >= 7;
const utc = (d) => new Date(d).toISOString().slice(0, 19) + 'Z';  // Damascus is three hours ahead, all year

export async function sell({ S, sight, centre, home, door, gov, done }) {
  const d = { ...DEFAULT, ...read() }, today = isoDay(), KINDS = demo || S.config?.features?.at_cost ? ['sale', 'cost', 'free'] : ['sale', 'free'], brings = demo || S.config?.features?.delivery === true, ships = !demo && S.config?.features?.shipping === true; d.from ||= today; d.bring &&= brings; d.ship &&= ships; let shops = [], map = null, home_ = {};
  const fromHome = () => d.shop === '', cooking = () => fromHome() && d.category === 'cooked';  // cooked at home: counted from the pot, not from a printed date
  const keeps = () => new Date(d.cooked).getTime() + 48 * 36e5, dayOf = (ms) => isoDay((ms - Date.now()) / 864e5), local = (ms) => new Date(ms - new Date(ms).getTimezoneOffset() * 6e4).toISOString().slice(0, 16);
  const unitNow = () => d.unit === OWN ? d.own.trim() : d.unit || USUAL[d.category] || 'حصة', away = () => fromHome() || d.third;  // away: not at the door of a shop, so somebody has to say where
  const last = () => cooking() ? d.cooked ? dayOf(keeps()) : '' : d.expires && [d.expires, isoDay(LONGEST)].sort()[0];
  const save = () => { try { sessionStorage.setItem(KEY, JSON.stringify(d)); } catch { try { sessionStorage.setItem(KEY, JSON.stringify({ ...d, photo: null })); } catch { /* this visit only */ } } };
  const calm = () => { say.textContent = ''; say.className = 'fine'; for (const x of $$('[aria-invalid]', form)) x.removeAttribute('aria-invalid'); };
  const set = (k, v) => { d[k] = v; if (k === 'old' || k === 'off' || k === 'price') reckon(k); save(); show(); calm(); };
  // Usual price, discount, price now: two of them say the third. Whatever was typed last stays.
  function reckon(k) {
    if (k !== 'old') d.by = k; const old = digits(d.old), put = (name, v) => { d[name] = v; form.elements[name].value = v; };
    if (d.by === 'off') { const off = digits(d.off), p = old * (100 - off) / 100; put('price', old && off > 0 && off < 100 ? String(old >= 100 ? Math.floor(p) : Math.floor(p * 100 + 1e-6) / 100) : ''); } else { const p = digits(d.price), off = old && p ? Math.floor((1 - p / old) * 100 + 1e-9) : 0; put('off', off > 0 ? String(off) : ''); }
  }
  const field = (label, control, ...more) => h('label.field', null, h('span', null, label), control, ...more);
  const maybe = (label) => `${label} (${t('optional')})`;
  const text = (k, props) => h('input', { name: k, value: d[k], autocomplete: 'off', oninput: (e) => set(k, e.target.value), ...props });
  const sum = (k) => text(k, { inputMode: 'decimal', dir: 'ltr', placeholder: '0', maxLength: 12 }), date = (k) => h('input', { type: 'date', name: k, value: d[k], min: today, onchange: (e) => set(k, e.target.value) });

  // --- the photograph
  const img = h('img', { alt: '', hidden: !d.photo, src: d.photo ?? '' }), snapText = h('b', null, t(d.photo ? 'snapAgain' : 'snap')), snapSay = h('p.fine.bad', { role: 'status' });
  const snap = h(`label.snap${d.photo ? '.full-pic' : ''}`, null, h('input', { type: 'file', name: 'photo', accept: 'image/*', onchange: async (e) => { const [f] = e.target.files; if (!f) return; snapSay.textContent = ''; try { d.photo = await small(f); img.src = d.photo; img.hidden = false; snap.classList.add('full-pic'); snapText.textContent = t('snapAgain'); save(); show(); } catch { snapSay.textContent = t('badPic'); } } }), img, h('span', null, snapText, h('small', null, t('snapP'))));
  // A first draft from the photograph. Locked until the server has somebody who can read it; price and date always stay with the giver.
  const reads = !demo && S.config?.features?.ai === true, readSay = h('p.fine', { role: 'status' }, t('readP')), read_ = h('button.btn.line.wide.read', { type: 'button', disabled: !reads, onclick: fromPicture }, t('read'), reads ? null : h('span.mark', null, t('soonTag'))); let drafted = {};
  async function fromPicture() {
    readSay.className = 'fine'; if (!d.photo) { readSay.textContent = t('readNeed'); return; } if (!user()) { save(); return door(() => { location.hash = 'sell'; sell({ S, sight, centre, home, door, gov, done }); }); }
    read_.disabled = true; readSay.textContent = t('reading'); const photo = d.photo, r = await readPicture(photo, lang).catch((e) => ({ found: false, code: e.code })); read_.disabled = false; if (photo !== d.photo) { readSay.textContent = t('readP'); return; }
    // What the giver has typed stays as it is.
    const mayWrite = (k) => !d[k].trim() || d[k] === drafted[k], put = (k, v, control) => { if (v && mayWrite(k)) { control.value = v; set(k, v); drafted[k] = v; } };
    if (r.found) { put('title', r.title, form.elements.title); put('category', r.category, cat); put('about', r.description, about); } readSay.textContent = r.found ? t('readOk') : r.code === 'RATE_LIMITED' ? wrong(r) : t('readNo');
  }

  // --- the rest
  const kinds = h('div.seg', { role: 'group', 'aria-label': t('kind') }, KINDS.map((k) => h('button', { type: 'button', 'data-kind': k, onclick: () => set('kind', k) }, t(`kindOf.${k}`))));
  const priceText = h('span'), oldText = h('span'), oldBox = h('label.field', null, oldText, sum('old')), priceBox = h('label.field', null, priceText, sum('price')), less = h('p.less', { role: 'status' }), countBox = field(t('count'), h('input', { name: 'count', type: 'number', min: 1, max: 60000, value: d.count, inputMode: 'numeric', oninput: (e) => set('count', e.target.value) }));
  const offBox = field(t('off'), text('off', { inputMode: 'numeric', dir: 'ltr', maxLength: 3, placeholder: '30' })), offs = h('div.chips.offs', { role: 'group', 'aria-label': t('off') }, OFFS.map((n) => h('button', { type: 'button', 'data-off': n, onclick: () => pickOff(n) }, n === 100 ? [`${n}%`, h('small', null, ` ${t('kindOf.free')}`)] : `${n}%`)));
  function pickOff(n) { if (n === 100) return set('kind', 'free'); d.kind = 'sale'; form.elements.off.value = n; set('off', String(n)); if (!digits(d.old)) form.elements.old.focus(); }
  const units = h('select', { name: 'unit', onchange: (e) => { set('unit', e.target.value); if (d.unit === OWN) form.elements.own.focus(); } }, NAMES.map((u) => h('option', { value: u }, unit(u))), h('option', { value: OWN }, t('unitOwn'))), ownUnit = field(t('unitWhat'), text('own', { maxLength: 30, placeholder: t('unitEg') }));
  const cat = h('select', { name: 'category', onchange: (e) => set('category', e.target.value) }, h('option', { value: '' }, t('cat')));
  const fillCats = () => { cat.replaceChildren(cat.firstChild, ...S.cats.map((c) => h('option', { value: c.slug }, c[`name_${document.documentElement.lang}`]))); cat.value = d.category; }; fillCats();
  const place = h('select', { name: 'shop', onchange: (e) => { if (e.target.value === 'new') { e.target.value = d.shop; return addNew(); } set('shop', e.target.value); } });
  const pin = h('div.placing.mini', null, h('div.street'), h('i.pinhere', { 'aria-hidden': 'true' }), h('button.tool.strong.here', { type: 'button', onclick: here }, t('hereNow'))), streets = h('div.chips', { role: 'group', 'aria-label': t('under') }), whose = h('h3'), whoSees = h('p.fine');
  const keeperBox = h('div.fields', null, h('div.two', null, field(t('keeperName'), text('keeper', { maxLength: 60, placeholder: t('keeperEg') })), field(maybe(t('keeperPhone')), text('keeperPhone', { type: 'tel', dir: 'ltr', maxLength: 20 }))), h('p.fine', null, t('keeperP')));
  const spot = h('div.fields.spot', null, whose, pin, streets, h('div.two', null, field(maybe(t('quarter')), text('quarter', { maxLength: 60 })), field(t('street'), text('street', { maxLength: 80 }))), field(t('landmark'), text('landmark', { maxLength: 120, placeholder: t('landmarkEg') })), whoSees, keeperBox);
  // From me or from a third place: one of the two, and bringing it can go with either.
  const tick = (k, label, more) => h('label', null, h('input', { type: 'checkbox', name: k, checked: d[k], onchange: (e) => { const on = e.target.checked, other = { pickup: 'third', third: 'pickup' }[k]; if (on && other) { d[other] = false; form.elements[other].checked = false; } set(k, on); } }), h('span', null, label), more);
  const feeBox = field(t('feeIs'), sum('fee')), companies = ships ? choice(d.carriers, (ids) => { d.carriers = ids; save(); calm(); }, () => { save(); door(() => { location.hash = 'sell'; sell({ S, sight, centre, home, door, gov, done }); }); }) : null, about = h('textarea', { name: 'about', rows: 2, maxLength: 1000, placeholder: t('detailsEg'), oninput: (e) => set('about', e.target.value) }, d.about);
  const expiry = field(t('expires'), date('expires')), pot = field(t('cookedAt'), h('input', { type: 'datetime-local', name: 'cooked', value: d.cooked, min: local(Date.now() - 24 * 36e5), max: local(Date.now()), onchange: (e) => set('cooked', e.target.value) }), h('small', null, t('cookedP')));
  const say = h('p.fine', { role: 'alert' }), go = h('button.btn.wide', { type: 'submit' }, t('publish')), look = h('ul.cards.preview', { inert: true });
  const form = h('form.fields', { noValidate: true, onsubmit: publish }, field(t('what'), text('title', { maxLength: 80, placeholder: t('whatEg') })), field(t('cat'), cat),
    h('div.field', null, h('span', null, t('kind')), kinds), h('div.two', null, countBox, field(t('unit'), units)), ownUnit, h('div.two', null, oldBox, offBox), offs, priceBox, less,
    expiry, pot, h('div.two', null, field(t('fromDay'), date('from')), field(t('toDay'), date('to'))),
    field(t('place'), place), h('fieldset.choose', null, h('legend', null, t('getHow')), tick('pickup', t('fromMe')), tick('third', t('fromThird'), h('small', null, t('thirdEg'))), brings ? tick('bring', t('iDeliver')) : null, ships ? tick('ship', t('shipSell')) : locked('checkbox', t('shipSell'))), feeBox, companies?.el ?? null, spot,
    field(maybe(t('callMe')), text('phone', { type: 'tel', dir: 'ltr', maxLength: 20, autocomplete: 'tel' }), h('small', null, t('callMeP'))), field(t('details'), about), say, go);
  open([h('h2', null, t('sellH')), h('div.maker', null, h('div', null, snap, snapSay, h('p.fine', null, t('needPic')), read_, readSay, h('h3', null, t('preview')), look), form)], { name: 'sell', shut: () => { map?.remove(); map = null; home(); } });

  function show() {
    const free = d.kind === 'free', old = digits(d.old), price = digits(d.price), off = !free && old && price ? Math.floor((1 - price / old) * 100) : 0, shop = shops.find((s) => s.id === d.shop);
    for (const b of $$('[data-kind]', kinds)) b.setAttribute('aria-pressed', b.dataset.kind === d.kind);
    const one = unitNow(), each = per(one) ? ` ${per(one)}` : ''; units.value = d.unit || one; ownUnit.hidden = d.unit !== OWN;
    oldBox.hidden = priceBox.hidden = free; offBox.hidden = d.kind !== 'sale'; offs.hidden = d.kind === 'cost'; for (const b of offs.children) b.setAttribute('aria-pressed', free ? b.dataset.off === '100' : Number(b.dataset.off) === digits(d.off)); oldText.textContent = t('oldPrice') + each; priceText.textContent = t(d.kind === 'cost' ? 'costPrice' : 'newPrice') + each; less.textContent = off > 0 ? t('lessBy', { n: off }) : ''; less.hidden = off <= 0 || d.kind === 'sale';
    spot.hidden = !away(); keeperBox.hidden = !d.third; whose.textContent = t(d.third ? 'whereThird' : 'whereMine'); whoSees.textContent = t(d.third ? 'thirdNote' : 'homeNote'); feeBox.hidden = !d.bring; if (companies) { companies.el.hidden = !d.ship; if (d.ship) companies.draw({ governorate: away() ? there : at_(d.shop), price: !free, category: d.category, cooked: d.category === 'cooked', expires: d.expires, today }); } expiry.hidden = cooking(); pot.hidden = !cooking(); const end = last(); if (end && (!d.to || d.to > end)) { d.to = end; form.elements.to.value = end; } form.elements.to.max = end; form.elements.from.max = [end || isoDay(AHEAD), isoDay(AHEAD)].sort()[0];
    look.replaceChildren(card({ id: '', offer_type: free ? 'free' : 'sale', title: d.title || t('what'), governorate: (away() && there) || gov, image: d.photo ? { url: d.photo } : null, provider: { name: shop?.name ?? null, kind: shop?.kind ?? 'individual' }, area: away() ? spotName : shop?.area ?? null, street: away() ? null : shop?.address?.street, unit_label: one, quantity_available: Number(d.count), price: free ? null : price, original_price: old || null, discount_percent: off > 0 ? off : null, expiry_date: cooking() ? null : d.expires || null, pickup_end: utc(ends()), delivery: d.bring, ships: d.ship }, { signed: true }));
    if (!d.expires && !cooking()) $('.till', look).textContent = t('expires'); if (!spot.hidden) pinMap();
  }
  // Where a shop stands: asked once, and only for the companies.
  function at_(id) { if (!id) return null; if (!(id in home_)) { home_[id] = null; get(`/providers/${id}`).then((p) => { home_[id] = p.governorate; show(); }).catch(() => {}); } return home_[id]; }
  function ends() { const night = new Date(`${d.to || last() || today}T23:59:00+03:00`).getTime(); return cooking() && d.cooked ? Math.min(night, keeps()) : night; }
  let asked = 0, turn = 0, guess = '', there = null, spotName = null;
  function under(zoom) {  // the streets under the pin, and the quarter as long as nobody typed one
    clearTimeout(asked); asked = setTimeout(async () => {
      const mine = ++turn; if (zoom < 15) { streets.replaceChildren(h('p.fine', null, t('tooFar'))); return; } const now = await around(d.at, map); if (mine !== turn || !pin.isConnected) return;
      streets.replaceChildren(...(now.streets.length ? streetButtons(now.streets, form.elements.street, () => set('street', form.elements.street.value)) : [h('p.fine', null, t('nostreet'))]));
      there = now.governorate; spotName = now.place; if (now.quarter && (!d.quarter || d.quarter === guess)) { guess = now.quarter; form.elements.quarter.value = guess; d.quarter = guess; save(); } show();
    }, 350);
  }
  function here() { navigator.geolocation?.getCurrentPosition(({ coords: c }) => map?.go?.({ center: [c.longitude, c.latitude], zoom: 17.5 }), () => { say.textContent = t('noPin'); }, { enableHighAccuracy: true, timeout: 12000 }); }
  async function pinMap() {
    if (map) return; map = { remove() {} }; const { streetMap } = await import('./map.js'), far_ = (S.street?.map.getZoom() ?? 0) < 11, c = d.at ?? S.me ?? (far_ ? centre() : S.street.map.getCenter()); if (!pin.isConnected) return;
    try { map = await streetMap(pin.firstChild, { tiles: S.config?.map?.tilejson_url, note: S.config?.map?.attribution, look: sight(), center: c, zoom: d.at ? 17 : 15.2, on: { move: (_, zoom, at) => { d.at = { lat: at.lat, lng: at.lng }; save(); under(zoom); } } }); if (!pin.isConnected) { map.remove(); map = null; } } catch { pin.hidden = true; }
  }
  function places() { place.replaceChildren(...shops.map((s) => h('option', { value: s.id }, s.name)), h('option', { value: '' }, t('homePlace')), h('option', { value: 'new' }, t('newShop'))); if (d.shop && !shops.some((s) => s.id === d.shop)) d.shop = ''; place.value = d.shop; }
  function addNew() { save(); S.afterShop = (p) => { d.shop = p.id; save(); location.hash = 'sell'; }; location.hash = 'add'; }
  async function mine() { if (!user()) return; const me = await get('/users/me').catch(() => null); shops = (me?.providers ?? []).filter((s) => s.kind !== 'individual' && s.name); if (!d.shop && shops.length && !d.street && !d.landmark) d.shop = shops[0].id; }

  function fault() {
    const free = d.kind === 'free', end = d.to || last();
    if (d.title.trim().length < 2) return ['title', 'title']; if (!d.category) return ['cat', 'category']; if (!free && !digits(d.old)) return ['old', 'old']; if (!free && !(digits(d.price) > 0 && digits(d.price) <= digits(d.old) * .9)) return ['price', 'price'];
    if (!(Number(d.count) >= 1)) return ['count', 'count']; if (d.unit === OWN && !d.own.trim()) return ['unit', 'own']; if (cooking()) { const age = Date.now() - new Date(d.cooked).getTime(); if (!(age > -3e5 && age < 24 * 36e5)) return ['cooked', 'cooked']; if (end > last()) return ['keep', 'to', { t: when(keeps()) }]; }
    else { if (!d.expires) return ['expiry', 'expires']; if (d.expires < today) return ['over', 'expires']; if (end > d.expires) return ['late', 'to', { t: day(d.expires) }]; if (end > last()) return ['far', 'to', { t: day(last()) }]; }
    if (d.from > end) return ['dates', 'from']; if (d.from > isoDay(AHEAD)) return ['soon', 'from', { t: day(isoDay(AHEAD)) }];
    if (!d.pickup && !d.third && !d.bring) return ['way', 'pickup']; if (d.ship && user() && !companies.able().length) return ['ship', 'ship']; if (away() && Math.max(d.street.trim().length, d.landmark.trim().length) < 2) return ['where', 'street']; if (d.third && d.keeper.trim().length < 2) return ['keeper', 'keeper']; if (d.third && d.keeperPhone.trim() && !phoned(d.keeperPhone)) return ['phone', 'keeperPhone']; if (d.phone.trim() && !phoned(d.phone)) return ['phone', 'phone']; return null;
  }
  async function publish(e) {
    e?.preventDefault(); calm(); const bad = fault();
    if (bad) { say.textContent = t(`bad.${bad[0]}`, bad[2]); say.classList.add('bad'); const f = form.elements[bad[1]]; f?.setAttribute('aria-invalid', 'true'); f?.focus(); return; }
    if (!user()) { save(); return door(() => { location.hash = 'sell'; sell({ S, sight, centre, home, door, gov, done }); }); }
    go.disabled = true; const free = d.kind === 'free', end = d.to || last(), mine_ = fromHome(), at = d.at ?? centre(), part = (k) => d[k].trim() || null, address = { quarter: part('quarter'), street: part('street'), building: null, floor: null, landmark: part('landmark') };
    try {
      const photo = d.photo ? await upload(d.photo) : null;
      const o = await post('/listings', { ...(mine_ ? {} : { provider_id: d.shop }), ...(away() ? { lat: at.lat, lng: at.lng, address, address_note: addressLine(address), pickup_place: d.third ? 'third' : 'landmark' } : {}), ...(d.third ? { keeper: { name: d.keeper.trim(), phone: part('keeperPhone') }, auto_accept: true } : {}), ...(part('phone') ? { contact_phone: part('phone') } : {}), unit_label: unitNow(), offer_type: free ? 'free' : 'sale', ...(d.kind === 'cost' && !demo ? { price_kind: 'cost' } : {}), title: d.title.trim(), category: d.category, ...(d.about.trim() ? { description: d.about.trim() } : {}),
        ...(photo ? demo ? { photo: d.photo } : { media_ids: [photo.id] } : {}), ...(free ? {} : { price: digits(d.price).toFixed(2), original_price: digits(d.old).toFixed(2) }), quantity: Number(d.count), ...(cooking() ? { cooked_at: utc(new Date(d.cooked).getTime()) } : { expiry_date: d.expires, expiry_class: 'use_by' }),
        pickup_start: d.from === today ? utc(Date.now()) : utc(`${d.from}T00:00:00+03:00`), pickup_end: utc(ends()), ...(d.bring ? { delivery: { pickup: d.pickup || d.third, fee: digits(d.fee).toFixed(2) } } : {}), ...(d.ship && user() ? { carriers: companies.able() } : {}) }, { once: crypto.randomUUID() });
      try { sessionStorage.removeItem(KEY); } catch { /* nothing was kept */ } done();
      open([h('div.done', null, card(o, { signed: true }).firstChild, h('h2', null, t('upH', { n: o.title })), h('p.sub', null, t('upP', { a: day(d.from), b: day(end) })), o.keeper ? (await import('./keep.js')).box(o) : null, h('p.row', null, h('a.btn', { href: `#offer=${o.id}` }, t('seeOffer')), h('a.btn.line', { href: '#sell', onclick: () => sell({ S, sight, centre, home, door, gov, done }) }, t('another')), h('a.link', { href: '#offers' }, t('myOffers'))))], { name: 'up', shut: home });
    } catch (x) { go.disabled = false; say.textContent = wrong(x); say.classList.add('bad'); }
  }
  places(); show(); if (!S.cats.length) get('/categories').then((l) => { S.cats = l; fillCats(); }).catch(() => {});
  await mine(); places(); show(); if (!d.title) form.elements.title.focus({ preventScroll: true });
}
