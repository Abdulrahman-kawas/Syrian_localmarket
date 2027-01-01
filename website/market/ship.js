// An offer that travels with a shipping company (docs/CONTRACT.md, section 31): the seller says which ones they work with, the
// customer picks one when reserving and pays its fee by hand on receipt, and both see here who has it now and what comes next.
import { get, post, put, user } from './api.js';
import { h, t, lang, keep, money, when, wrong, addressLine, mine as named } from './ui.js';
import { CODES } from './words.js';
import { howMuch } from './units.js';
import { open } from './page.js';

const COLD = ['meat', 'fish', 'dairy_eggs', 'frozen'], KEY = 'parcel';
const phoned = (v) => String(v).replace(/[^\d٠-٩]/g, '').length >= 7;
export const company = (c) => `\u2068${c[`name_${lang}`] || c.name_ar}\u2069`;
const place = (code) => named(GOVS[CODES.indexOf(code)]);
const days = (n) => t(`daysN.${n === 1 ? 'one' : n === 2 ? 'two' : n <= 10 ? 'few' : 'many'}`, { n });
const link = (text, onclick) => h('button.link', { type: 'button', onclick }, text);
const phone = (n) => n ? h('span', null, ' ', h('a.tel', { href: `tel:${n}`, dir: 'ltr' }, n)) : null;
const fee = (c, same) => { const n = same ? c.fee_same : c.fee_other; return n === null ? t('shipFeeAsk') : Number(n) ? t('shipFee', { n: money(n) }) : t('feeFree'); };
const target = (c) => { const s = c.shipping, g = s.governorate && place(s.governorate), town = s.town ?? ''; return [town, g && !town.includes(g) ? g : '', s.office ? t('shipAtOffice') : addressLine(c.delivery?.address)].filter(Boolean).join(t('comma')); };

/** Locked: it stands there, says "soon", and cannot be pressed. */
export const locked = (type, label) => h('label.off', null, h('input', { type, disabled: true }), h('span', null, label), h('span.mark', null, t('soonTag')));

// ---------- the seller: which companies
/** Why a company cannot take it, in words, or nothing. The server decides; this says so before. */
function why(c, o) {
  if (o.governorate && !c.governorates.includes(o.governorate)) return t('shipWhy.place', { g: place(o.governorate) });
  if (o.price && !c.collects) return t('shipWhy.price'); if (COLD.includes(o.category) && !c.cold) return t('shipWhy.cold');
  return o.expires && Math.round((new Date(o.expires) - new Date(o.today)) / 864e5) <= c.days ? t('shipWhy.late', { n: days(c.days) }) : null;
}
/** A list to choose from. `picked`: what is chosen so far, or nothing yet; `tell` hears every change. */
export function choice(picked, tell, signIn) {
  const list = h('div.choose.companies', { role: 'group', 'aria-label': t('shipPick') }), say = h('p.fine', null, t('loading')), el = h('div.queue', null, h('b', null, t('shipPick')), list, say); let items = null, asked = false, last = {}, chosen = new Set(picked ?? []);
  async function load() {
    if (asked) return; if (!user()) { say.replaceChildren(t('shipIn'), ' ', signIn ? link(t('inH'), signIn) : ''); return; } asked = true;
    try { const r = await get('/carriers'); items = r.items; if (!picked) chosen = new Set(r.mine); draw(last); tell([...chosen]); } catch (e) { asked = false; say.textContent = wrong(e); }
  }
  function draw(o) {
    last = o; load(); if (!items) return; say.textContent = o.cooked ? t('shipCooked') : items.length ? t('shipSellP') : t('shipNone'); list.hidden = !!o.cooked || !items.length;
    list.replaceChildren(...items.map((c) => { const no = why(c, o); return h(`label${no ? '.off' : ''}`, null, h('input', { type: 'checkbox', value: c.id, disabled: !!no, checked: !no && chosen.has(c.id), onchange: (e) => { e.target.checked ? chosen.add(c.id) : chosen.delete(c.id); tell([...chosen]); } }), h('span', null, company(c)), h('small', null, no ?? [t('shipIn_', { n: days(c.days) }), o.price ? t('shipCollects') : ''].filter(Boolean).join(t('comma')))); }));
  }
  /** Those among the chosen ones that can take it as it stands now. */
  const able = () => last.cooked ? [] : (items ?? []).filter((c) => chosen.has(c.id) && !why(c, last)).map((c) => c.id);
  return { el, draw, able };
}
/** On the page of one's own offer: what was chosen, to be changed at any time. */
export function own(o, today) {
  const say = h('p.fine', { role: 'status' }), save = h('button.btn.line', { type: 'button', hidden: true, onclick: async () => { save.disabled = true; say.className = 'fine'; try { await put(`/listings/${o.id}`, 'PATCH', { carriers: list.able() }); say.textContent = t('kept'); save.hidden = true; } catch (e) { say.textContent = wrong(e); say.classList.add('bad'); } save.disabled = false; } }, t('keepIt'));
  const list = choice(o.carrier_ids, () => { save.hidden = false; say.textContent = ''; }); list.el.append(save, say); const facts = { governorate: o.governorate, price: o.price, category: o.category, cooked: o.category === 'cooked' || !!o.cooked_at, expires: o.expiry_date, today };
  list.draw(facts); return list.el;
}

// ---------- the customer: with whom, and to where
/** The fields, and `read()`: what to send, or what is missing. `redraw` is called when what is to be paid may have changed. */
export function to(from, companies, was, redraw = () => {}) {
  let kept = {}; try { kept = { ...JSON.parse(keep('address') ?? '{}'), ...JSON.parse(keep(KEY) ?? '{}') }; } catch { /* nothing kept */ } const d = { ...kept, ...was }; let c = companies.find((x) => x.id === d.carrier) ?? companies[0], office = !c.to_door || !!d.office;
  const field = (label, control, ...more) => h('label.field', null, h('span', null, label), control, ...more), text = (k, props) => h('input', { name: `ship-${k}`, value: d[k] ?? '', maxLength: 80, oninput: (e) => { d[k] = e.target.value; e.target.removeAttribute('aria-invalid'); }, ...props });
  const gov = h('select', { name: 'ship-gov', onchange: () => { d.gov = gov.value; draw(); } }), price = h('p.fine', { role: 'status' });
  const who = h('fieldset.choose', null, h('legend', null, t('shipWith'))), how = h('fieldset.choose', null, h('legend', null, t('shipHow')), ['door', 'office'].map((k) => h('label', null, h('input', { type: 'radio', name: 'ship-how', value: k, onchange: () => { office = k === 'office'; draw(); } }), h('span', null, t(k === 'door' ? 'shipDoor' : 'shipOffice')))));
  const inputs = { town: text('town', { autocomplete: 'address-level2' }), name: text('name', { autocomplete: 'name', maxLength: 60 }), phone: text('phone', { type: 'tel', dir: 'ltr', autocomplete: 'tel', maxLength: 20 }), street: text('street', { autocomplete: 'address-line1' }), building: text('building'), floor: text('floor'), landmark: text('landmark', { placeholder: t('landmarkEg') }) };
  const door = h('div.fields', null, field(t('street'), inputs.street), h('div.two', null, field(t('building'), inputs.building), field(t('floor'), inputs.floor)), field(t('landmark'), inputs.landmark));
  who.append(...companies.map((x) => h('label', null, h('input', { type: 'radio', name: 'ship-who', value: x.id, checked: x === c, onchange: () => { c = x; if (!c.to_door) office = true; fill(); draw(); } }), h('span', null, company(x)), h('small', { 'data-of': x.id }))));
  const el = h('div.fields', null, who, h('div.two', null, field(t('here'), gov), field(t('shipTown'), inputs.town)), how, door, field(t('shipName'), inputs.name, h('small', null, t('shipNameP'))), field(t('yourPhone'), inputs.phone), h('p.fine', null, t('shipPhone')), price);
  function fill() { const want = d.gov ?? from; gov.replaceChildren(...CODES.filter((g) => c.governorates.includes(g)).map((g) => h('option', { value: g }, place(g)))); gov.value = c.governorates.includes(want) ? want : c.governorates.includes(from) ? from : gov.options[0].value; }
  function draw() {
    how.hidden = !c.to_door; door.hidden = office; for (const r of how.querySelectorAll('input')) r.checked = (r.value === 'office') === office;
    for (const x of companies) who.querySelector(`[data-of="${x.id}"]`).textContent = [t('shipIn_', { n: days(x.days) }), fee(x, gov.value === from)].join(t('comma')); redraw();
  }
  fill(); draw();
  return { el, pays: (all) => { price.textContent = all ? t('shipPayAll', { n: money(all) }) : t('shipPay'); }, read() {
    const v = (k) => inputs[k].value.trim() || null, need = [['town', (x) => x?.length >= 2], ['name', (x) => x?.length >= 2], ['phone', (x) => x && phoned(x)]].find(([k, ok]) => !ok(v(k)));
    const no = need ? [t('shipNeed'), inputs[need[0]]] : !office && !v('street') && !v('landmark') ? [t('shipNeedDoor'), inputs.street] : null; if (no) { no[1].setAttribute('aria-invalid', 'true'); no[1].focus(); return { missing: no[0] }; }
    keep(KEY, JSON.stringify({ carrier: c.id, gov: gov.value, office, ...Object.fromEntries(Object.keys(inputs).map((k) => [k, v(k)])) }));
    return { value: { carrier_id: c.id, governorate: gov.value, town: v('town'), office, name: v('name'), phone: v('phone'), address: office ? {} : { street: v('street'), building: v('building'), floor: v('floor'), landmark: v('landmark') } } };
  } };
}

// ---------- the customer: where it is now
/** The page of something that is shipped, from the first moment to the last. `parts`: what the page of a reservation has anyway. */
export function page(c, { stop, back, say, again, home, write, late }) {
  const s = c.shipping, name = company(s.carrier), o = c.listing, sent = s.sent_at, live = c.state === 'awaiting_giver' || c.state === 'reserved', ask = c.handover?.needs_my_confirmation;
  const fact = (k, ...v) => v.some(Boolean) ? h('div', null, h('dt', null, k), h('dd', null, ...v)) : null, row = (...x) => h('p.row', null, ...x, back), all = Number(c.total_price ?? 0);
  const act = (path, body) => async (e) => { const b = e.currentTarget; b.disabled = true; say.className = 'fine'; say.textContent = ''; try { await post(`/claims/${c.id}/${path}`, body); again(true); } catch (x) { b.disabled = false; say.textContent = wrong(x); say.classList.add('bad'); } };
  const facts = h('dl.facts', null, fact(o.title, [howMuch(c.quantity, o.unit_label), all ? money(all) : t('free')].filter(Boolean).join(' · ')), fact(t('shipWith'), name, phone(s.carrier.phone)), fact(t('shipRef'), s.ref && h('bdi', { dir: 'ltr' }, s.ref)), fact(t('shipWhere'), target(c)), fact(t('shipName'), s.name && h('bdi', null, s.name)), fact(t('shipAtDoor'), live && [all ? money(all) : '', s.fee_from === null ? t('shipFeeAsk') : Number(s.fee_from) ? t('shipFee', { n: money(s.fee_from) }) : t('feeFree')].filter(Boolean).join(' + ')));
  const show = (head, sub, ...kids) => open([h('h2', null, head), sub ? h('p.sub', null, sub) : null, ...kids, say], { shut: home, name: 'parcel' });
  if (ask) return show(t('shipAskH'), t('shipAskP', { n: name }), facts, h('p.row', null, h('button.btn', { type: 'button', onclick: act('confirm', { agree: true }) }, t('shipYes')), h('button.btn.line', { type: 'button', onclick: act('confirm', { agree: false }) }, t('shipNo'))), row(write));
  if (c.handover?.disputed_at) return show(o.title, t('shipNoP'), facts, row(write));
  if (!live) return show(o.title, t(`shipEnd.${c.end_reason}`) ?? t(`states.${c.state}`), row());
  if (sent) return show(t('shipGoneH', { n: name }), t('shipGoneP', { t: when(sent), d: days(s.carrier.days) }), facts, h('button.btn.wide', { type: 'button', onclick: act('handover', { client_event_id: crypto.randomUUID(), method: 'attest', occurred_at: `${new Date().toISOString().slice(0, 19)}Z` }) }, t('shipGot')), h('p.fine', null, t('shipGotP')), row(write));
  const waiting = c.state === 'awaiting_giver', change = link(t('shipChange'), edit);
  show(t(waiting ? 'waitH' : 'shipWaitH'), t(waiting ? 'shipWaitD' : 'shipWaitP', { t: when(waiting ? c.accept_by : c.hold_expires_at), n: name }), facts, h('p.fine', null, t('shipLock')), row(change, write, stop));
  async function edit() {
    change.disabled = true; try {
      const full = await get(`/listings/${o.id}`), companies = full.carriers.length ? full.carriers : [s.carrier], a = c.delivery?.address ?? {}, form = to(o.governorate, companies, { carrier: s.carrier.id, gov: s.governorate, town: s.town, office: s.office, name: s.name, phone: c.delivery?.phone, ...a }); form.pays(all); late();
      const go = h('button.btn.wide', { type: 'submit' }, t('keepIt')); show(t('shipChange'), null, h('form.take.moved', { noValidate: true, onsubmit: async (e) => { e.preventDefault(); say.className = 'fine'; say.textContent = ''; const r = form.read(); if (r.missing) { say.textContent = r.missing; say.classList.add('bad'); return; } go.disabled = true; try { await put(`/claims/${c.id}/shipping`, 'PUT', r.value); again(true); } catch (x) { go.disabled = false; say.textContent = wrong(x); say.classList.add('bad'); } } }, form.el, go), h('p.row', null, link(t('no'), () => again(true)), back));
    } catch (x) { change.disabled = false; say.textContent = wrong(x); say.classList.add('bad'); }
  }
}

// ---------- the seller: to whom, and who has it
/** What stands under the name of whoever reserved. `act(path, body)` sends it and draws the row anew. */
export function giver(c, act) {
  const s = c.shipping, name = company(s.carrier), ref = h('input', { name: 'ref', value: s.ref ?? '', maxLength: 40, dir: 'ltr', autocomplete: 'off' });
  const out = [s.carrier.phone ? h('p.sub', null, name, phone(s.carrier.phone)) : null, (target(c) || s.name) && h('p.sub', null, `${t('bringTo')} `, [s.name && `\u2068${s.name}\u2069`, target(c)].filter(Boolean).join(t('comma')), c.delivery?.phone ? phone(c.delivery.phone) : null)];
  if (c.total_price && c.state === 'reserved' && !s.sent_at) out.push(h('p.fine', null, t('shipTell', { n: money(c.total_price) })));
  const slip = (label, button) => h('form.fields', { onsubmit: act('sent', () => ({ ref: ref.value.trim() })) }, h('label.field', null, h('span', null, label), h('span.say-it', null, ref, h('button.btn', { type: 'submit' }, button)))), maybe = `${t('shipRef')} (${t('optional')})`;
  if (s.sent_at && c.state === 'reserved') { const back = link(t('shipBack'), () => back.replaceWith(h('span.row', null, t('shipBackSure'), link(t('shipBackYes'), act('returned')), link(t('no'), (e) => e.currentTarget.parentNode.replaceWith(back))))); out.push(h('p.sub', null, t('shipSentAt', { t: when(s.sent_at) })), slip(t('shipRef'), t('keepIt')), h('p.row', null, back)); }
  else if (c.state === 'reserved') out.push(h('p.fine', null, t('shipTill', { t: when(c.hold_expires_at) })), slip(maybe, t('shipSent')));
  else if (c.end_reason === 'not_sent') out.push(h('p.fine', null, t('shipLate')), slip(maybe, t('shipSent')));
  return out.filter(Boolean);
}
