// Your own offer: your photograph, your name for it, your price, your dates, your way of getting it to people.
// What is typed is kept until it is up, also while somebody signs in or puts their shop on the map in between.
import { get, post, user, upload, readPicture, demo } from './api.js';
import { $, $$, h, t, lang, day, when, isoDay, card, small, wrong } from './ui.js';
import { open } from './page.js';

const KEY = 'draft', DEFAULT = { title: '', photo: null, category: '', kind: 'sale', old: '', price: '', count: 1, expires: '', from: '', to: '', shop: '', note: '', at: null, pickup: true, bring: false, fee: '', about: '', cooked: '' };
const LONGEST = 29, AHEAD = 14;  // the server's limits: an offer lasts to the 30th day at most and starts within two weeks
const read = () => { try { return JSON.parse(sessionStorage.getItem(KEY)) ?? {}; } catch { return {}; } };
const digits = (v) => Number(String(v).replace(/[٠-٩]/g, (d) => d.charCodeAt(0) - 1632).replace(/[^\d.]/g, '')) || 0;
const utc = (d) => new Date(d).toISOString().slice(0, 19) + 'Z';  // Damascus is three hours ahead, all year

export async function sell({ S, sight, centre, home, door, gov, done }) {
  const d = { ...DEFAULT, ...read() }, today = isoDay(), KINDS = demo || S.config?.features?.at_cost ? ['sale', 'cost', 'free'] : ['sale', 'free'], brings = demo || S.config?.features?.delivery === true; d.from ||= today; let shops = [], map = null;
  const fromHome = () => d.shop === '', cooking = () => fromHome() && d.category === 'cooked';  // cooked at home: counted from the pot, not from a printed date
  const keeps = () => new Date(d.cooked).getTime() + 48 * 36e5, dayOf = (ms) => isoDay((ms - Date.now()) / 864e5), local = (ms) => new Date(ms - new Date(ms).getTimezoneOffset() * 6e4).toISOString().slice(0, 16);
  const last = () => cooking() ? d.cooked ? dayOf(keeps()) : '' : d.expires && [d.expires, isoDay(LONGEST)].sort()[0];
  const save = () => { try { sessionStorage.setItem(KEY, JSON.stringify(d)); } catch { try { sessionStorage.setItem(KEY, JSON.stringify({ ...d, photo: null })); } catch { /* this visit only */ } } };
  const calm = () => { say.textContent = ''; say.className = 'fine'; for (const x of $$('[aria-invalid]', form)) x.removeAttribute('aria-invalid'); };
  const set = (k, v) => { d[k] = v; save(); show(); calm(); };
  const field = (label, control, ...more) => h('label.field', null, h('span', null, label), control, ...more);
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
  const priceText = h('span'), oldBox = field(t('oldPrice'), sum('old')), priceBox = h('label.field', null, priceText, sum('price')), less = h('p.less', { role: 'status' }), countText = h('span'), countBox = h('label.field', null, countText, h('input', { name: 'count', type: 'number', min: 1, max: 60000, value: d.count, inputMode: 'numeric', oninput: (e) => set('count', e.target.value) }));
  const cat = h('select', { name: 'category', onchange: (e) => set('category', e.target.value) }, h('option', { value: '' }, t('cat')));
  const fillCats = () => { cat.replaceChildren(cat.firstChild, ...S.cats.map((c) => h('option', { value: c.slug }, c[`name_${document.documentElement.lang}`]))); cat.value = d.category; }; fillCats();
  const place = h('select', { name: 'shop', onchange: (e) => { if (e.target.value === 'new') { e.target.value = d.shop; return addNew(); } set('shop', e.target.value); } });
  const pin = h('div.placing.mini', null, h('div.street'), h('i.pinhere', { 'aria-hidden': 'true' })), atHome = h('div.fields', null, pin, field(t('landmark'), text('note', { maxLength: 120, placeholder: t('landmarkEg') }), h('small', null, t('homeNote'))));
  const tick = (k, label, more) => h('label', null, h('input', { type: 'checkbox', name: k, checked: d[k], onchange: (e) => set(k, e.target.checked) }), h('span', null, label), more);
  const feeBox = field(t('feeIs'), sum('fee')), about = h('textarea', { name: 'about', rows: 2, maxLength: 1000, placeholder: t('detailsEg'), oninput: (e) => set('about', e.target.value) }, d.about);
  const expiry = field(t('expires'), date('expires')), pot = field(t('cookedAt'), h('input', { type: 'datetime-local', name: 'cooked', value: d.cooked, min: local(Date.now() - 24 * 36e5), max: local(Date.now()), onchange: (e) => set('cooked', e.target.value) }), h('small', null, t('cookedP')));
  const say = h('p.fine', { role: 'alert' }), go = h('button.btn.wide', { type: 'submit' }, t('publish')), look = h('ul.cards.preview', { inert: true });
  const form = h('form.fields', { noValidate: true, onsubmit: publish }, field(t('what'), text('title', { maxLength: 80, placeholder: t('whatEg') })), field(t('cat'), cat),
    h('div.field', null, h('span', null, t('kind')), kinds), h('div.two', null, oldBox, priceBox), less, countBox,
    expiry, pot, h('div.two', null, field(t('fromDay'), date('from')), field(t('toDay'), date('to'))),
    field(t('place'), place), atHome,
    brings ? h('fieldset.choose', null, h('legend', null, t('getHow')), tick('pickup', t('fromMe')), tick('bring', t('iDeliver'))) : null, brings ? feeBox : null,
    field(t('details'), about), say, go);
  open([h('h2', null, t('sellH')), h('div.maker', null, h('div', null, snap, snapSay, h('p.fine', null, t('needPic')), read_, readSay, h('h3', null, t('preview')), look), form)], { name: 'sell', shut: () => { map?.remove(); map = null; home(); } });

  function show() {
    const free = d.kind === 'free', old = digits(d.old), price = digits(d.price), off = !free && old && price ? Math.floor((1 - price / old) * 100) : 0, shop = shops.find((s) => s.id === d.shop);
    for (const b of $$('[data-kind]', kinds)) b.setAttribute('aria-pressed', b.dataset.kind === d.kind);
    oldBox.hidden = priceBox.hidden = free; priceText.textContent = t(d.kind === 'cost' ? 'costPrice' : 'newPrice'); countText.textContent = t(free ? 'portions' : 'count'); less.textContent = off > 0 ? t('lessBy', { n: off }) : ''; less.hidden = off <= 0;
    atHome.hidden = d.shop !== ''; feeBox.hidden = !d.bring; expiry.hidden = cooking(); pot.hidden = !cooking(); const end = last(); if (end && (!d.to || d.to > end)) { d.to = end; form.elements.to.value = end; } form.elements.to.max = end; form.elements.from.max = [end || isoDay(AHEAD), isoDay(AHEAD)].sort()[0];
    look.replaceChildren(card({ id: '', offer_type: free ? 'free' : 'sale', title: d.title || t('what'), governorate: gov, image: d.photo ? { url: d.photo } : null, provider: { name: shop?.name ?? null, kind: shop?.kind ?? 'individual' }, area: null, price: free ? null : price, original_price: old || null, discount_percent: off > 0 ? off : null, expiry_date: cooking() ? null : d.expires || null, pickup_end: utc(ends()), delivery: d.bring }, { signed: true }));
    if (!d.expires && !cooking()) $('.till', look).textContent = t('expires'); if (!atHome.hidden) homeMap();
  }
  function ends() { const night = new Date(`${d.to || last() || today}T23:59:00+03:00`).getTime(); return cooking() && d.cooked ? Math.min(night, keeps()) : night; }
  async function homeMap() {
    if (map) return; map = { remove() {} }; const { streetMap } = await import('./map.js'), c = d.at ?? S.street?.map.getCenter() ?? centre(); if (!pin.isConnected) return;
    try { map = await streetMap(pin.firstChild, { tiles: S.config?.map?.tilejson_url, note: S.config?.map?.attribution, look: sight(), center: c, zoom: d.at ? 16 : 14, on: { move: (_, __, at) => { d.at = { lat: at.lat, lng: at.lng }; save(); } } }); if (!pin.isConnected) { map.remove(); map = null; } } catch { pin.hidden = true; }
  }
  function places() { place.replaceChildren(...shops.map((s) => h('option', { value: s.id }, s.name)), h('option', { value: '' }, t('homePlace')), h('option', { value: 'new' }, t('newShop'))); if (d.shop && !shops.some((s) => s.id === d.shop)) d.shop = ''; place.value = d.shop; }
  function addNew() { save(); S.afterShop = (p) => { d.shop = p.id; save(); location.hash = 'sell'; }; location.hash = 'add'; }
  async function mine() { if (!user()) return; const me = await get('/users/me').catch(() => null); shops = (me?.providers ?? []).filter((s) => s.kind !== 'individual' && s.name); if (!d.shop && shops.length && !d.note) d.shop = shops[0].id; }

  function fault() {
    const free = d.kind === 'free', end = d.to || last();
    if (d.title.trim().length < 2) return ['title', 'title']; if (!d.category) return ['cat', 'category']; if (!free && !digits(d.old)) return ['old', 'old']; if (!free && !(digits(d.price) > 0 && digits(d.price) <= digits(d.old) * .9)) return ['price', 'price'];
    if (!(Number(d.count) >= 1)) return ['count', 'count']; if (cooking()) { const age = Date.now() - new Date(d.cooked).getTime(); if (!(age > -3e5 && age < 24 * 36e5)) return ['cooked', 'cooked']; if (end > last()) return ['keep', 'to', { t: when(keeps()) }]; }
    else { if (!d.expires) return ['expiry', 'expires']; if (d.expires < today) return ['over', 'expires']; if (end > d.expires) return ['late', 'to', { t: day(d.expires) }]; if (end > last()) return ['far', 'to', { t: day(last()) }]; }
    if (d.from > end) return ['dates', 'from']; if (d.from > isoDay(AHEAD)) return ['soon', 'from', { t: day(isoDay(AHEAD)) }];
    if (d.shop === '' && d.note.trim().length < 2) return ['where', 'note']; if (!d.pickup && !d.bring) return ['way', 'pickup']; return null;
  }
  async function publish(e) {
    e?.preventDefault(); calm(); const bad = fault();
    if (bad) { say.textContent = t(`bad.${bad[0]}`, bad[2]); say.classList.add('bad'); const f = form.elements[bad[1]]; f?.setAttribute('aria-invalid', 'true'); f?.focus(); return; }
    if (!user()) { save(); return door(() => { location.hash = 'sell'; sell({ S, sight, centre, home, door, gov, done }); }); }
    go.disabled = true; const free = d.kind === 'free', end = d.to || last(), home_ = fromHome(), at = d.at ?? centre();
    try {
      const photo = d.photo ? await upload(d.photo) : null;
      const o = await post('/listings', { ...(home_ ? { lat: at.lat, lng: at.lng, address_note: d.note.trim(), pickup_place: 'landmark' } : { provider_id: d.shop }), offer_type: free ? 'free' : 'sale', ...(d.kind === 'cost' && !demo ? { price_kind: 'cost' } : {}), title: d.title.trim(), category: d.category, ...(d.about.trim() ? { description: d.about.trim() } : {}),
        ...(photo ? demo ? { photo: d.photo } : { media_ids: [photo.id] } : {}), ...(free ? {} : { price: digits(d.price).toFixed(2), original_price: digits(d.old).toFixed(2) }), quantity: Number(d.count), ...(cooking() ? { cooked_at: utc(new Date(d.cooked).getTime()) } : { expiry_date: d.expires, expiry_class: 'use_by' }),
        pickup_start: d.from === today ? utc(Date.now()) : utc(`${d.from}T00:00:00+03:00`), pickup_end: utc(ends()), ...(d.bring ? { delivery: { pickup: d.pickup, fee: digits(d.fee).toFixed(2) } } : {}) }, { once: crypto.randomUUID() });
      try { sessionStorage.removeItem(KEY); } catch { /* nothing was kept */ } done();
      open([h('div.done', null, card(o, { signed: true }).firstChild, h('h2', null, t('upH', { n: o.title })), h('p.sub', null, t('upP', { a: day(d.from), b: day(end) })), h('p.row', null, h('a.btn', { href: `#offer=${o.id}` }, t('seeOffer')), h('a.btn.line', { href: '#sell', onclick: () => sell({ S, sight, centre, home, door, gov, done }) }, t('another')), h('a.link', { href: '#offers' }, t('myOffers'))))], { name: 'up', shut: home });
    } catch (x) { go.disabled = false; say.textContent = wrong(x); say.classList.add('bad'); }
  }
  places(); show(); if (!S.cats.length) get('/categories').then((l) => { S.cats = l; fillCats(); }).catch(() => {});
  await mine(); places(); show(); if (!d.title) form.elements.title.focus({ preventScroll: true });
}
