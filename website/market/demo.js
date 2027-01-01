// A stand-in for the server, for looking at the page before there is one. Same requests, same answers (docs/CONTRACT.md).
// Nothing leaves this browser. Delete this file once config.js has an address.
import { Refused } from './api.js';
import { CODES } from './words.js';
import { SAMPLE_CODE } from './config.js';

const HOUR = 36e5, now = Date.now(), iso = (t) => new Date(t).toISOString().slice(0, 19) + 'Z';
const PLACE = { 'SY-DI': [33.513, 36.292, 'دمشق', 'Damascus'], 'SY-RD': [33.571, 36.402, 'دوما', 'Douma'], 'SY-HL': [36.202, 37.134, 'حلب', 'Aleppo'], 'SY-HI': [34.732, 36.713, 'حمص', 'Homs'], 'SY-HM': [35.131, 36.757, 'حماة', 'Hama'], 'SY-LA': [35.531, 35.79, 'اللاذقية', 'Latakia'], 'SY-TA': [34.889, 35.886, 'طرطوس', 'Tartus'], 'SY-ID': [35.93, 36.633, 'إدلب', 'Idlib'], 'SY-RA': [35.951, 39.009, 'الرقة', 'Raqqa'], 'SY-DY': [35.336, 40.146, 'دير الزور', 'Deir ez-Zor'], 'SY-HA': [36.503, 40.748, 'الحسكة', 'Hasakah'], 'SY-DR': [32.625, 36.106, 'درعا', 'Daraa'], 'SY-SU': [32.709, 36.569, 'السويداء', 'As-Suwayda'], 'SY-QU': [33.125, 35.824, 'القنيطرة', 'Quneitra'] };
const WHAT = [  // title, category, price, old price, giver, kind, days until it expires, picture
  ['جبنة بيضا، كيلو', 'dairy_eggs', 360, 600, 'ألبان الوادي', 'grocery', 12, 'cheese'], ['صينية بقلاوة', 'sweets', 240, 350, 'حلويات السلام', 'sweets', 9, 'sweets'], ['رز، حصة لشخص', 'cooked', 0, 0, null, 'individual', 2, 'rice'],
  ['كنافة نابلسية، كيلو', 'sweets', 420, 700, 'حلويات الورد', 'sweets', 4, 'kunafa'], ['لبنة بلدية، نص كيلو', 'dairy_eggs', 180, 300, 'سوبرماركت الساحة', 'supermarket', 7, 'labneh'], ['صحن بيض', 'dairy_eggs', 300, 450, 'مزرعة الغوطة', 'farm', 10, 'eggs'],
  ['مرطبان مربى', 'packaged', 150, 250, 'مستودع الخير', 'warehouse', 25, 'jam'], ['ربطة خبز', 'bread', 25, 40, 'فرن النور', 'bakery', 3, 'bread']];
const id = (n) => `00000000-0000-4000-8000-${String(n).padStart(12, '0')}`;
const samples = [];
CODES.forEach((g, k) => { const [lat, lng, ar, en] = PLACE[g], many = [8, 5, 7, 6, 4, 6, 4, 3, 3, 3, 4, 3, 3, 2][k]; for (let i = 0; i < many; i++) { const [title, category, price, old, who, kind, days, shot] = WHAT[(i + k) % 8], n = samples.length + 1, home = kind === 'individual', at = [lat + Math.sin(n * 5) * .006 * (1 + n % 3), lng + Math.cos(n * 3) * .007 * (1 + n % 3)];
  samples.push({ id: id(n), offer_type: price ? 'sale' : 'free', status: 'active', title, category, image: { url: `photo/${shot}_s.webp` }, provider: { id: id(9000 + n), name: who, kind, verified: !home && i % 3 !== 2, deals: 12 + n * 3 }, area: { name_ar: ar, name_en: en }, governorate: g, price: price ? `${price}.00` : null, original_price: price ? `${old}.00` : null, discount_percent: price ? Math.floor((1 - price / old) * 100) : null, currency: 'SYP', unit_label: null, quantity_available: null, expiry_date: iso(now + days * 24 * HOUR).slice(0, 10), expiry_class: days < 5 ? 'use_by' : 'best_before', pickup_start: iso(now - HOUR), pickup_end: iso(now + (days - 1) * 24 * HOUR + n * 13 % 7 * HOUR), distance_m: null, location_exact: !home,
    description: null, storage_note: null, contains: [], images: [], location: { lat: at[0], lng: at[1], exact: !home }, pickup_place: home ? 'landmark' : 'premises', address_note: home ? null : 'جنب الجامع', phone: null, hold_minutes: home ? 60 : null, max_per_person: price ? 3 : null, is_mine: false, auto_accept: !home, my_claim: null, claim_block: null, delivery: !home && i % 2 === 0 ? { pickup: true, fee: i % 4 ? '0.00' : '25.00' } : null, trust: { verified: !home && i % 3 !== 2, deals: 12 + n * 3, people: 9 + n * 2 } }); } });
// Some bread that somebody has paid for already, so that others take it as a gift.
for (const o of samples.filter((o) => o.category === 'bread' && o.provider.verified)) samples.push({ ...o, id: id(7000 + samples.length), offer_type: 'free', price: null, original_price: null, discount_percent: null, max_per_person: null, delivery: null, quantity_available: 4, paid_forward: true });
// One in every governorate is reserved by somebody else already, so that there is something to wait for.
CODES.forEach((g, k) => { const o = samples.findLast((x) => x.governorate === g && x.price && x.provider.kind !== 'individual'); if (o) Object.assign(o, { status: 'reserved', quantity_available: 0, delivery: null, until: iso(now + (4 + k) * HOUR), before: k % 3 }); });
{ const at = Object.fromEntries(CODES.map((g) => [g, 0])); for (const o of samples) o.turn = at[o.governorate]++; samples.sort((a, b) => a.turn - b.turn); }  // mixed, so that the whole country shows
const teaser = ({ id, offer_type, title, category, image, governorate, area, discount_percent, expiry_date, expiry_class, pickup_end, delivery }) => ({ delivers: !!delivery, id, offer_type, title, category, image, governorate, area, discount_percent, expiry_date, expiry_class, pickup_end });
// Shops without an offer today, too. A shop that somebody adds here is kept in this browser.
const spare = [['صيدلية الشفاء', 'other'], ['مطعم الشرفة', 'restaurant'], ['بقالية النجمة', 'grocery'], ['محمصة الركن', 'other']], STREETS = [['شارع الياسمين', 'Yasmin Street'], ['شارع النارنج', 'Naranj Street'], ['طلعة السنديان', 'Sindyan Rise']];
const shops = [...samples.filter((o) => o.provider.name && !o.paid_forward).map((o, i) => ({ id: o.provider.id, name: o.provider.name, kind: o.provider.kind, lat: o.location.lat, lng: o.location.lng, verified: o.provider.verified, address: { street: STREETS[i % 3][0], building: String(3 + i % 40), floor: null, landmark: 'جنب الجامع', quarter: null }, live_offers: 1 })),
  ...CODES.flatMap((g, k) => spare.map(([name, kind], i) => ({ id: id(5000 + k * 10 + i), name, kind, lat: PLACE[g][0] + Math.sin(k + i * 2) * .006, lng: PLACE[g][1] + Math.cos(k + i * 2.4) * .007, verified: i === 1, address: { street: STREETS[i % 3][0], building: null, floor: null, landmark: null, quarter: null }, live_offers: 0 })))];
const added = (v) => { try { if (v) localStorage.setItem('demo.shops', JSON.stringify(v)); return JSON.parse(localStorage.getItem('demo.shops')) ?? []; } catch { return v ?? []; } };
// What somebody offers here, with their own name for it and their own photograph.
let own = []; const ownOffers = (v) => { if (v) own = v; try { if (v) localStorage.setItem('demo.offers', JSON.stringify(v)); return JSON.parse(localStorage.getItem('demo.offers')) ?? own; } catch { return own; } };
const rooms = new Map(), kept = (key, none) => { try { return JSON.parse(localStorage.getItem(key)) ?? none; } catch { return none; } }, hold = (key, v) => { try { localStorage.setItem(key, JSON.stringify(v)); } catch { /* full or private: this visit only */ } return v; };
// The line for what is reserved (section 24). Here the turn comes by itself after a few seconds.
const waits = (v) => v ? hold('demo.waits', v) : kept('demo.waits', {}), told = (v) => v ? hold('demo.notices', v) : kept('demo.notices', []);
const tell = (type, data) => told([{ id: `${String(Date.now()).padStart(15, '0')}-${type}`, type, data, read: false, created_at: iso(Date.now()) }, ...told()].slice(0, 20));
const lineOf = (o, mine) => { const at = waits()[o.id]; return o.status !== 'reserved' || mine ? null : { waiting: o.before + (at ? 1 : 0), place: at ? o.before + 1 : null, until: o.until, can_join: !at }; };
const reserve = (o, amount, delivery, turn) => { const cost = Number(o.price ?? 0) * amount + Number(delivery ? o.delivery?.fee ?? 0 : 0), list = store(), c = { id: crypto.randomUUID(), record_no: `DI-7W0X-${100 + list.length}`, role: 'receiver', state: 'reserved', quantity: amount, is_free: !o.price, total_price: cost ? cost.toFixed(2) : null, delivery: delivery ?? null, created_at: iso(Date.now()), accept_by: null, hold_expires_at: o.pickup_end, server_time: iso(Date.now()), listing: o, provider: o.provider, counterparty: { first_name: null, phone: null }, pickup: { place: 'premises', ...o.location, address_note: o.address_note ?? 'عند باب البناية' }, proof_kit: { live_key: b64(32), qr_token: b64(104), pickup_code: '042917' }, handover: null }; store([c, ...list]); if (turn) tell('turn_ready', { claim_id: c.id, listing_id: o.id, title: o.title, state: 'reserved' }); return c; };
function turnsNow() { const all = waits(); for (const [key, at] of Object.entries(all)) if (Date.now() - at > 12000) { delete all[key]; waits(all); const o = samples.find((x) => x.id === key); if (o) reserve(o, 1, null, true); } }
// Somebody has reserved my first offer, and two more wait for it. They cannot answer here.
const PEOPLE = [['مها', 6, 5], ['أحمد', 0, 0], ['ريم', 3, 3]], mineFirst = () => ownOffers()[0], trustOf = ([, deals, people]) => ({ verified: false, deals, people });
const askers = () => { const o = mineFirst(); return o && !kept('demo.handed', []).includes(o.id) ? [{ id: `c-${o.id}`, record_no: 'DI-7W0X-90', role: 'giver', state: 'reserved', quantity: 1, is_free: !o.price, total_price: o.price, delivery: null, created_at: iso(Date.now()), hold_expires_at: o.pickup_end, server_time: iso(Date.now()), listing: o, provider: o.provider, counterparty: { first_name: PEOPLE[0][0], phone: null, trust: trustOf(PEOPLE[0]) } }] : []; };
const inLine = (o) => o.id === mineFirst()?.id && o.quantity_available <= 1 ? PEOPLE.slice(1).map((p, i) => ({ id: `w${i}-${o.id}`, place: i + 1, first_name: p[0], since: iso(now - (3 - i) * HOUR), trust: trustOf(p), conversation_id: null, can_write: o.provider.kind !== 'individual' })) : [];
const ownCard = (o) => o.id === mineFirst()?.id ? { ...o, live_claims: askers().length, waiting: inLine(o).length } : { ...o, live_claims: 0, waiting: 0 };
const roomOf = (key, title, who, role) => { if (!rooms.has(key)) rooms.set(key, { id: key, listing_id: key, listing_title: title, claim_id: null, role, with: { name: who, kind: null }, can_send: true, list: [] }); return rooms.get(key); };
const store = (v) => { try { if (v) localStorage.setItem('demo.claims', JSON.stringify(v)); return JSON.parse(localStorage.getItem('demo.claims')) ?? []; } catch { return v ?? []; } };
const far = (a, b) => Math.round(Math.hypot((a.lat - b.lat) * 111320, (a.lng - b.lng) * 90000) / 10) * 10;
const b64 = (n) => btoa(String.fromCharCode(...Array.from({ length: n }, (_, i) => (i * 37 + 11) & 255))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const NAMES = { bread: ['خبز ومعجنات', 'Bread & pastries'], vegetables: ['خضرة', 'Vegetables'], cooked: ['طبخ ووجبات', 'Cooked meals'], sweets: ['حلويات', 'Sweets'], dairy_eggs: ['ألبان وأجبان وبيض', 'Dairy & eggs'], meat: ['لحوم وفروج', 'Meat & poultry'], packaged: ['معلبات ومغلفات', 'Canned & packaged'] };
// The one account of this browser.
let self = null; const person = (v) => { if (v !== undefined) self = v; try { if (v) localStorage.setItem('demo.me', JSON.stringify(v)); else if (v === null) localStorage.removeItem('demo.me'); return JSON.parse(localStorage.getItem('demo.me')) ?? self; } catch { return self; } };

// Paid for somebody else. Nobody sits at the other end here, so a shop answers by itself after a few seconds.
let paidKept = []; const paidList = (v) => { if (v) paidKept = v; try { if (v) localStorage.setItem('demo.paid', JSON.stringify(v)); return JSON.parse(localStorage.getItem('demo.paid')) ?? paidKept; } catch { return paidKept; } };
const PAID = { end_reason: null, payer_name: null, listing_id: null, amount: null, currency: 'SYP', note: null, sent_way: null, sent_ref: null, pay_to: null, phone: null, gift: null, taken: 0, needs_dates: false, due_at: null, received_at: null };
const giftOf = (x) => { const o = samples.find((s) => s.id === x.listing_id), shop = [...added(), ...shops].find((s) => s.id === x.provider.id), g = o?.governorate ?? CODES.reduce((a, b) => far({ lat: PLACE[a][0], lng: PLACE[a][1] }, shop) < far({ lat: PLACE[b][0], lng: PLACE[b][1] }, shop) ? a : b); return { ...(o ?? { ...samples[0], provider: { id: shop.id, name: shop.name, kind: shop.kind, verified: shop.verified }, title: x.title, category: x.category, image: null, governorate: g, area: { name_ar: PLACE[g][2], name_en: PLACE[g][3] }, location: { lat: shop.lat, lng: shop.lng, exact: true }, description: null, expiry_date: x.gift.pickup_end.slice(0, 10) }), id: x.gift.id, offer_type: 'free', price: null, original_price: null, discount_percent: null, max_per_person: null, delivery: null, quantity_available: x.quantity, pickup_end: x.gift.pickup_end, paid_forward: true, is_mine: x.side === 'shop' }; };
const upFor = (x, end) => ({ ...x, state: 'received', due_at: null, received_at: iso(Date.now()), needs_dates: true, pay_to: null, gift: { id: crypto.randomUUID(), status: 'active', pickup_end: end ?? samples.find((s) => s.id === x.listing_id)?.pickup_end ?? iso(Date.now() + 48 * HOUR) } });
function paidNow() {
  const list = paidList(), next = list.map((x) => x.side !== 'payer' || Date.now() - x.at < 6000 ? x : x.state === 'asked' ? { ...x, state: 'agreed', amount: `${30 * x.quantity}.00`, at: Date.now(), due_at: iso(Date.now() + 168 * HOUR), pay_to: account(x.provider) } : x.state === 'sent' ? { ...upFor(x), at: Date.now() } : x);
  return next.some((x, i) => x !== list[i]) ? paidList(next) : list;
}
const account = (shop) => [{ service: 'sham_cash', label: null, account: 'TEST-0000', holder: shop.name }];
function paid(method, p, body, q, no) {
  const list = paidNow(), [, , pid, act] = p.split('/'), own = added()[0];
  if (!pid && method === 'POST') {
    const o = body.listing_id && samples.find((s) => s.id === body.listing_id), shop = o?.provider ?? shops.find((s) => s.id === body.provider_id) ?? no(409, 'SHOP_NOT_VERIFIED'); if (list.filter((x) => x.side === 'payer' && ['asked', 'agreed', 'sent'].includes(x.state)).length >= 5) no(409, 'PAID_LIMIT', { max: 5 });
    const x = { ...PAID, id: crypto.randomUUID(), side: 'payer', at: Date.now(), state: o ? 'agreed' : 'asked', provider: { id: shop.id, name: shop.name, kind: shop.kind }, listing_id: o?.id ?? null, title: o?.title ?? body.title, category: o?.category ?? body.category, quantity: body.quantity, amount: o ? (Number(o.price) * body.quantity).toFixed(2) : null, note: body.note ?? null, pay_to: o ? account(shop) : null, due_at: iso(Date.now() + (o ? 168 : 72) * HOUR), created_at: iso(Date.now()) };
    paidList([x, ...list]); return x;
  }
  if (!pid) {
    if (q.side === 'shop' && own && !list.some((x) => x.side === 'shop')) { const like = { ...PAID, side: 'shop', provider: { id: own.id, name: own.name, kind: own.kind }, created_at: iso(Date.now()), needs_dates: true }; paidList([{ ...like, id: crypto.randomUUID(), state: 'asked', payer_name: 'سامر', title: 'ربطة خبز', category: 'bread', quantity: 5, due_at: iso(Date.now() + 72 * HOUR) }, { ...like, id: crypto.randomUUID(), state: 'sent', payer_name: 'مها', title: 'لبن، كيلو', category: 'dairy_eggs', quantity: 3, amount: '450.00', sent_way: 'sham_cash', sent_ref: 'TEST-1' }, ...list]); }
    return { items: paidList().filter((x) => x.side === (q.side ?? 'payer')), has_more: false, next_cursor: null };
  }
  const x = list.find((y) => y.id === pid) ?? no(404, 'NOT_FOUND'); if (!act) return x; const shut = (why) => ({ ...x, state: 'closed', end_reason: why, due_at: null, pay_to: null });
  const y = act === 'sent' ? { ...x, state: 'sent', sent_way: body.way, sent_ref: body.reference ?? null, due_at: null, at: Date.now() } : act === 'price' ? { ...x, state: 'agreed', amount: body.amount, due_at: iso(Date.now() + 168 * HOUR) } : act === 'missing' ? { ...x, state: 'agreed', due_at: iso(Date.now() + 168 * HOUR) } : act === 'close' ? shut(x.side === 'payer' ? 'cancelled' : x.state === 'asked' || x.state === 'agreed' ? 'declined' : 'returned') : upFor(x, body.pickup_end);
  paidList(list.map((z) => z.id === pid ? y : z)); return y;
}

export async function answer(method, path, body = {}, access) {
  await new Promise((r) => setTimeout(r, 120));
  const [p, qs] = path.split('?'), q = Object.fromEntries(new URLSearchParams(qs)), no = (status, code, details) => { throw new Refused(status, { code, details }); };
  const pick = (all) => all.filter((o) => (!q.governorate || o.governorate === q.governorate) && (!q.category || o.category === q.category) && (!q.offer_type || o.offer_type === q.offer_type) && (!q.q || o.title.includes(q.q)) && (!q.ids || q.ids.split(',').includes(o.id)));
  turnsNow(); const offers = [...ownOffers().filter((o) => o.pickup_end > iso(Date.now())), ...paidNow().filter((x) => x.state === 'received').map(giftOf), ...samples], free = offers.filter((o) => o.status === 'active');
  if (p === '/config') return { sign_in: { google_client_id: null, email: true, password: false }, map: { provider: 'openfreemap', tilejson_url: 'https://tiles.openfreemap.org/planet', attribution: 'OpenFreeMap © OpenMapTiles © OpenStreetMap' }, features: {} };
  if (p === '/categories') return Object.entries(NAMES).map(([slug, [name_ar, name_en]]) => ({ slug, name_ar, name_en }));
  if (p === '/governorates') return CODES.map((code) => ({ code, center: { lat: PLACE[code][0], lng: PLACE[code][1] } }));
  if (p === '/public/map') return { items: CODES.map((g) => ({ governorate: g, offers: free.filter((o) => o.governorate === g).length, free: 0 })), total: free.length };
  if (p === '/public/offers') { const all = pick(free); return { items: all.slice(0, Number(q.limit) || 12).map(teaser), total: all.length, capped: false }; }
  if (p.startsWith('/public/offers/')) return teaser(offers.find((o) => o.id === p.slice(15)) ?? no(404, 'NOT_FOUND'));
  if (p === '/complaints') return { id: crypto.randomUUID() };
  if (p === '/auth/email/start') return { expires_in: 600, resend_after: 60, dev_code: SAMPLE_CODE };
  if (p === '/auth/email/verify') { if (body.code !== SAMPLE_CODE) no(422, 'WRONG_CODE'); const old = person(); if (!body.first_name && !old) no(409, 'NAME_NEEDED', { first_name: null, last_name: null }); person({ alias: null, phone: null, governorate: null, first_name: body.first_name, last_name: body.last_name, ...old, email: body.email }); return { access_token: 'demo', refresh_token: 'demo', user: { id: id(1), ...person() } }; }
  if (p === '/auth/logout') return null;
  if (p === '/geo/coverage') { const inside = q.lat > 32.3 && q.lat < 37.4 && q.lng > 35.6 && q.lng < 42.4; return { supported: inside, country_name_ar: null, country_name_en: null, governorate: inside ? CODES.reduce((a, b) => far({ lat: PLACE[a][0], lng: PLACE[a][1] }, q) < far({ lat: PLACE[b][0], lng: PLACE[b][1] }, q) ? a : b) : null }; }
  const all = [...added(), ...shops];
  if (p === '/shops') { const [w, s, e, n] = q.bbox.split(',').map(Number); return { items: all.filter((o) => o.lng > w && o.lng < e && o.lat > s && o.lat < n).map((o) => ({ ...o, live_offers: access ? o.live_offers : null })), capped: false }; }
  if (p === '/shops/on-street') return { items: all.filter((o) => o.address?.street === q.street && far(o, { lat: Number(q.lat), lng: Number(q.lng) }) < 1500) };
  if (p === '/geo/address') { const k = Math.abs(Math.round(q.lat * 2000) + Math.round(q.lng * 2000)); return { supported: true, governorate: null, place: null, quarter: null, streets: [0, 1].map((i) => ({ name_ar: STREETS[(k + i) % 3][0], name_en: STREETS[(k + i) % 3][1], distance_m: 6 + i * 21 })), near: all.map((o) => ({ id: o.id, name: o.name, kind: o.kind, distance_m: far(o, { lat: Number(q.lat), lng: Number(q.lng) }) })).filter((o) => o.distance_m <= 40).slice(0, 5) }; }
  if (p === '/geo/search') return [...CODES.map((g) => ({ type: 'place', id: g, name_ar: PLACE[g][2], name_en: PLACE[g][3], governorate: g, lat: PLACE[g][0], lng: PLACE[g][1] })), ...all.map((o) => ({ type: 'shop', id: o.id, name_ar: o.name, name_en: null, governorate: null, lat: o.lat, lng: o.lng }))].filter((o) => o.name_ar.includes(q.q) || o.name_en?.toLowerCase().includes(q.q.toLowerCase())).slice(0, 8);
  if (!access) no(401, 'UNAUTHORIZED');
  if (p === '/users/me') {
    if (method === 'DELETE') { if (body.code !== SAMPLE_CODE) no(422, 'WRONG_CODE'); person(null); return null; } if (method === 'PATCH') person({ ...person(), ...body });
    const mine = store(); return { id: id(1), first_name: '', last_name: '', email: null, alias_change_from: null, verified: false, ...person(), unread_notices: told().length, unread_messages: 0, live_claims: mine.filter((c) => c.state === 'reserved').length, completed_pickups: mine.filter((c) => c.state === 'completed').length, completed_handovers: 0, providers: added().map((o) => ({ id: o.id, name: o.name, kind: o.kind, role: 'owner' })) };
  }
  if (p === '/users/me/notices') return { items: told(), has_more: false, next_cursor: null };
  if (p === '/listings' && method === 'POST') {
    const shop = all.find((o) => o.id === body.provider_id), at = shop ?? body, g = CODES.reduce((a, b) => far({ lat: PLACE[a][0], lng: PLACE[a][1] }, at) < far({ lat: PLACE[b][0], lng: PLACE[b][1] }, at) ? a : b), image = body.photo ? { url: body.photo } : null;
    const o = { id: crypto.randomUUID(), offer_type: body.offer_type, status: 'active', title: body.title, category: body.category, image, images: [], provider: { id: shop?.id ?? null, name: shop?.name ?? null, kind: shop?.kind ?? 'individual', verified: false }, area: { name_ar: PLACE[g][2], name_en: PLACE[g][3] }, governorate: g, price: body.price ?? null, original_price: body.original_price ?? null, discount_percent: body.price ? Math.floor((1 - body.price / body.original_price) * 100) : null, currency: 'SYP', quantity_available: body.quantity, expiry_date: body.expiry_date ?? null, expiry_class: body.expiry_class ?? null, cooked_at: body.cooked_at ?? null, pickup_start: body.pickup_start, pickup_end: body.pickup_end, location_exact: !!shop, description: body.description ?? null, storage_note: null, contains: [], location: { lat: at.lat, lng: at.lng, exact: !!shop }, address: shop?.address ?? null, address_note: shop ? null : body.address_note, phone: null, max_per_person: body.price ? 3 : null, delivery: body.delivery ?? null, is_mine: true, my_claim: null, claim_block: null, trust: {} };
    try { ownOffers([o, ...ownOffers()]); } catch { /* full: this visit only */ } return o;
  }
  if (p === '/listings/mine') return { items: offers.filter((o) => o.is_mine).map(ownCard), has_more: false, next_cursor: null };
  if (p === '/listings/waiting') return { items: Object.keys(waits()).map((key) => samples.find((o) => o.id === key)).filter(Boolean).map((o) => ({ listing: o, line: lineOf(o) })) };
  if (p.endsWith('/wait')) { const o = offers.find((x) => x.id === p.split('/')[2]) ?? no(404, 'NOT_FOUND'), all = waits(); if (method === 'DELETE') { delete all[o.id]; waits(all); return null; } if (Object.keys(all).length >= 5) no(409, 'WAIT_LIMIT', { max: 5 }); all[o.id] ??= Date.now(); waits(all); return { ...lineOf(o), can_join: false }; }
  if (p.endsWith('/waits')) return { items: inLine(offers.find((x) => x.id === p.split('/')[2]) ?? no(404, 'NOT_FOUND')) };
  if (p.startsWith('/listings/') && method === 'DELETE') { ownOffers(ownOffers().filter((o) => o.id !== p.slice(10))); return null; }
  if (p === '/conversations' && method === 'GET') return { items: [...rooms.values()].filter((r) => r.list.length).map(({ list, ...r }) => ({ ...r, last_message: list[0].content, last_message_at: list[0].created_at, unread_count: 0 })).sort((a, b) => a.last_message_at < b.last_message_at ? 1 : -1), has_more: false, next_cursor: null };
  if (p === '/conversations') {
    if (body.wait_id) { const o = mineFirst(), w = inLine(o).find((x) => x.id === body.wait_id) ?? no(404, 'NOT_FOUND'); return roomOf(w.id, o.title, w.first_name, 'giver'); }
    const c = [...store(), ...askers()].find((x) => x.id === body.claim_id), o = c?.listing ?? offers.find((x) => x.id === body.listing_id) ?? no(404, 'NOT_FOUND'); return c?.role === 'giver' ? roomOf(c.id, o.title, c.counterparty.first_name, 'giver') : roomOf(o.id, o.title, o.provider.name ?? 'صاحب البيت', 'receiver');
  }
  if (p.startsWith('/conversations/')) { const { list } = rooms.get(p.split('/')[2]) ?? no(404, 'NOT_FOUND'); if (p.endsWith('/read')) return null; if (method === 'POST') list.unshift({ id: crypto.randomUUID(), mine: true, content: body.content, created_at: iso(Date.now()) }); return method === 'POST' ? list[0] : { items: list }; }
  if (p === '/paid' || p.startsWith('/paid/')) return paid(method, p, body, q, no);
  if (p.startsWith('/providers/')) { const list = added(), o = list.find((x) => x.id === p.slice(11)) ?? no(404, 'NOT_FOUND'); if (method === 'PATCH') { if (body.pay_to?.some((a) => /^\d{16}$/.test(a.account.replace(/\D/g, '')))) no(422, 'VALIDATION_ERROR'); Object.assign(o, body); added(list); } return { pay_to: [], ...o, trust: { verified: false } }; }
  if (p === '/providers' && method === 'POST') { const o = { id: crypto.randomUUID(), name: body.name, kind: body.kind, lat: body.lat, lng: body.lng, verified: false, address: body.address, live_offers: 0 }; added([o, ...added()]); return o; }
  const mine = store(), seen = (o) => ({ ...o, distance_m: q.lat ? far(o.location, { lat: Number(q.lat), lng: Number(q.lng) }) : null, my_claim: mine.filter((c) => c.listing.id === o.id && c.state === 'reserved').map((c) => ({ id: c.id, state: c.state }))[0] ?? null, line: lineOf(o, mine.some((c) => c.listing.id === o.id && c.state === 'reserved')), ...(o.status === 'reserved' ? { claim_block: { code: 'ALREADY_TAKEN', until: null } } : {}), ...(o.is_mine ? ownCard(o) : {}) });
  if (p === '/listings') { const all = pick(q.held ? offers.filter((o) => o.status === 'reserved') : q.ids ? offers : free).map(seen); all.sort((a, b) => q.sort === 'nearest' ? a.distance_m - b.distance_m : q.sort === 'discount' ? (b.discount_percent ?? 100) - (a.discount_percent ?? 100) : a.pickup_end < b.pickup_end ? -1 : 1); const s = Number(q.cursor) || 0; return { items: all.slice(s, s + 20), has_more: all.length > s + 20, next_cursor: String(s + 20) }; }
  if (p.startsWith('/listings/')) return seen(offers.find((o) => o.id === p.slice(10)) ?? no(404, 'NOT_FOUND'));
  if (p === '/map') { const [w, s, e, n] = q.bbox.split(',').map(Number); return { mode: 'places', clusters: [], places: pick(free).filter(({ location: l }) => l.lng > w && l.lng < e && l.lat > s && l.lat < n).map((o) => ({ key: o.id, kind: 'provider', ...o.location, name: o.provider.name, listing_count: 1, free_count: o.price ? 0 : 1, from_price: o.price, listing_ids: [o.id] })) }; }
  if (p === '/claims' && method === 'POST') {
    const o = offers.find((x) => x.id === body.listing_id), amount = body.quantity ?? 1; if (mine.filter((c) => c.state === 'reserved').length >= 3) no(409, 'CLAIM_LIMIT', { max: 3 });
    if (o.status === 'reserved') no(409, 'ALREADY_TAKEN'); return reserve(o, amount, body.delivery);
  }
  if (p === '/claims' && q.role === 'giver') return { items: askers(), has_more: false, next_cursor: null };
  if (p === '/claims') return { items: mine.filter((c) => (c.state === 'reserved') === (q.state === 'open')), has_more: false, next_cursor: null };
  if (p.endsWith('/handover')) { const c = askers().find((x) => x.id === p.split('/')[2]) ?? no(404, 'NOT_FOUND'); hold('demo.handed', [...kept('demo.handed', []), c.listing.id]); return { ...c, state: 'completed' }; }
  const [, , cid, act] = p.split('/'), c = mine.find((x) => x.id === cid) ?? no(404, 'NOT_FOUND');
  if (act === 'presence') return { server_time: iso(Date.now()), show_step: Math.floor(Date.now() / 6e4), changes_at: iso((Math.floor(Date.now() / 6e4) + 1) * 6e4), tap_allowed: true, claim_state: c.state, poll_after_s: 4 };
  if (act === 'cancel') { c.state = 'cancelled'; c.proof_kit = null; store(mine); }
  return { ...c, server_time: iso(Date.now()) };
}
