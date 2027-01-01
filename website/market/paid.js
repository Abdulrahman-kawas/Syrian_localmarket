// Paid for somebody else: one person pays the shop, and another takes it as a gift (docs/CONTRACT.md, section 23).
// The money goes straight to the shop, by hand or to its own account. Here both only write down what they did.
import { get, post, put, user, demo } from './api.js';
import { $, h, t, lang, when, day, isoDay, money, wrong } from './ui.js';
import { NAMES, USUAL, unit, amount, per } from './units.js';
import { open, door } from './page.js';

const LONGEST = 29, WAYS = ['sham_cash', 'bank', 'other'];  // an offer lasts to the 30th day at most
const number = (v) => Number(String(v).replace(/[٠-٩]/g, (d) => d.charCodeAt(0) - 1632).replace(/[^\d.]/g, '')) || 0;
const field = (label, control, small) => h('label.field', null, h('span', null, label), control, small ? h('small', null, small) : null), maybe = (label) => `${label} (${t('optional')})`;
const way = (a) => a.service === 'sham_cash' ? t('payBy.sham_cash') : a.label || t(`payBy.${a.service}`), named = (p) => p.quantity > 1 ? `${p.title} · ${amount(p.quantity, p.unit_label)}` : p.title;
const bad = (say, text, control) => { say.textContent = text; say.classList.add('bad'); control?.setAttribute('aria-invalid', 'true'); control?.focus(); };
const oops = (say, e) => bad(say, wrong(e));

/** From an offer with a price, or for anything else a shop sells: then the shop says how much. */
export function ask(at, { offer, shop, back }) {
  if (!user()) return door(() => ask(at, { offer, shop, back }));
  const once = crypto.randomUUID(), most = Math.min(offer?.quantity_available ?? 100, 100), say = h('p.fine', { role: 'alert' }), sum = h('p.sum', { role: 'status' });
  const count = h('input', { name: 'count', type: 'number', min: 1, max: most, value: 1, inputMode: 'numeric', oninput: () => add() }), add = () => sum.replaceChildren(h('span', null, t('sum')), h('b', null, money(Number(offer.price) * Math.max(1, number(count.value))))); if (offer) add();
  const units = h('select', { name: 'unit', onchange: () => { units.chosen = true; } }, NAMES.map((u) => h('option', { value: u }, unit(u))));
  const cat = h('select', { name: 'category', onchange: () => { if (!units.chosen) units.value = USUAL[cat.value] ?? NAMES[0]; } }, h('option', { value: '' }, t('cat'))), fill = (l) => cat.append(...l.map((c) => h('option', { value: c.slug }, c[`name_${lang}`]))); if (shop) at.S.cats.length ? fill(at.S.cats) : get('/categories').then(fill).catch(() => {});
  const what = h('input', { name: 'title', maxLength: 80, autocomplete: 'off', placeholder: t('paidWhatEg') }), note = h('input', { name: 'note', maxLength: 300, autocomplete: 'off' }), go = h('button.btn.wide', { type: 'submit' }, t(offer ? 'paidGo' : 'paidAskGo'));
  open([h('h2', null, t('paidFor')), h('p.by', null, h('b', null, offer?.provider.name ?? shop.name), offer ? ` · ${offer.title} · ${money(offer.price)} ${per(offer.unit_label)}` : ''), h('p.sub', null, t(offer ? 'paidHow' : 'paidAskP')),
    h('form.fields.paid', { noValidate: true, onsubmit: send }, offer ? null : field(t('paidWhat'), what), offer ? null : field(t('cat'), cat), offer ? field(t('count') + (per(offer.unit_label) ? ` (${unit(offer.unit_label)})` : ''), count) : h('div.two', null, field(t('count'), count), field(t('unit'), units)), field(maybe(t('paidNote')), note), offer ? sum : null, h('p.fine', null, t('paidDirect')), say, go),
    back ? h('p.row', null, h('button.link', { type: 'button', onclick: back }, t('back'))) : null], { shut: at.home });
  async function send(e) {
    e.preventDefault(); say.className = 'fine'; for (const x of [what, cat, count]) x.removeAttribute('aria-invalid'); const n = number(count.value);
    if (shop && what.value.trim().length < 2) return bad(say, t('bad.title'), what); if (shop && !cat.value) return bad(say, t('bad.cat'), cat); if (!(n >= 1 && n <= most)) return bad(say, t('paidMost', { n: most }), count);
    go.disabled = true; try { const p = await post('/paid', { ...(offer ? { listing_id: offer.id } : { provider_id: shop.id, title: what.value.trim(), category: cat.value, unit_label: units.value }), quantity: Math.round(n), ...(note.value.trim() ? { note: note.value.trim() } : {}) }, { once }); location.hash = `paid=${p.id}`; } catch (x) { go.disabled = false; oops(say, x); }
  }
}

/** One of them, as the payer or as the shop sees it. */
let watch = 0;
export async function one(at, id) {
  if (!user()) return door(() => one(at, id));
  try { draw(at, await get(`/paid/${id}`)); } catch (e) { open([h('h2', null, t('paidH')), h('p', null, wrong(e)), all_()], { shut: at.home }); }
}
const all_ = (side = 'payer') => h('a.link', { href: side === 'shop' ? '#paid=shop' : '#paid' }, t('paidAll'));
function draw(at, p) {
  clearTimeout(watch); const say = h('p.fine', { role: 'alert' }), shop = p.side === 'shop', left = p.quantity - p.taken, over = p.gift && new Date(p.gift.pickup_end) <= Date.now();
  const act = (what, body) => async (e) => {
    e.preventDefault(); say.className = 'fine'; say.textContent = ''; const data = body ? body(e) : {}; if (!data) return; const b = e.submitter ?? e.currentTarget; b.disabled = true;
    try { draw(at, await post(`/paid/${p.id}/${what}`, data)); at.done(); } catch (x) { if (x.code === 'INVALID_STATE') return one(at, p.id); b.disabled = false; oops(say, x); }
  };
  const link = (text, f) => h('button.link', { type: 'button', onclick: f }, text), phone = p.phone ? h('p.fine', null, `${t('phone')} `, h('a', { href: `tel:${p.phone}`, dir: 'ltr' }, p.phone)) : null, by = p.due_at ? when(p.due_at) : '';
  const sure = (text, label, f) => { const b = link(label, () => b.replaceWith(h('span.row', null, text, link(t('paidYes'), f), link(t('no'), () => draw(at, p))))); return b; };
  // The dates of the gift: only when there is no live offer to take them from.
  const until = h('input', { type: 'date', name: 'expires', min: isoDay(), onchange: () => { if (until.value) { last.max = [until.value, isoDay(LONGEST)].sort()[0]; if (!last.value || last.value > last.max) last.value = last.max; } } }), last = h('input', { type: 'date', name: 'to', min: isoDay(), max: isoDay(LONGEST) });
  const dates = () => h('div.two', null, field(t('expires'), until), field(t('toDay'), last));
  const gift = () => { if (!p.needs_dates) return {}; if (!until.value) return bad(say, t('bad.expiry'), until); if (until.value < isoDay()) return bad(say, t('bad.over'), until); const end = last.value || last.max; if (end > until.value) return bad(say, t('bad.late', { t: day(until.value) }), last); return { expiry_date: until.value, expiry_class: 'use_by', pickup_end: new Date(`${end}T23:59:00+03:00`).toISOString().slice(0, 19) + 'Z' }; };
  const given = () => h('p', null, t('paidTaken', { a: p.taken, b: p.quantity })), see = () => p.gift && !over ? h('a.btn.line', { href: `#offer=${p.gift.id}` }, t('seeOffer')) : null;

  const payer = {
    asked: () => [h('p', null, t('paidAsked', { t: by })), phone, link(t('paidOff'), act('close'))],
    agreed: () => {
      const ways = ['hand', ...new Set((p.pay_to ?? []).map((a) => a.service))], how = h('select', { name: 'way' }, [...new Set([...ways, 'other'])].map((w) => h('option', { value: w, selected: ways.length > 1 && w === ways[1] }, t(`payBy.${w}`)))), ref = h('input', { name: 'ref', maxLength: 60, dir: 'ltr', autocomplete: 'off' });
      return [h('p', null, t('paidPay', { t: by })), p.pay_to?.length ? [h('ul.pays', null, p.pay_to.map((a) => h('li', null, h('b', null, way(a)), a.holder ? h('span', null, a.holder) : null, h('bdi', { dir: 'ltr' }, a.account), link(t('copy'), async (e) => { const b = e.currentTarget; try { await navigator.clipboard.writeText(a.account); b.textContent = t('copied'); } catch { /* no clipboard here: it can be marked by hand */ } })))), h('p.fine', null, t('paidCheck'))] : h('p.fine', null, t('paidNoAccount')), phone,
        h('form.fields', { onsubmit: act('sent', () => ({ way: how.value, ...(ref.value.trim() ? { reference: ref.value.trim() } : {}) })) }, h('div.two', null, field(t('paidBy'), how), field(maybe(t('paidRef')), ref)), h('button.btn.wide', { type: 'submit' }, t('paidDid'))), h('p.row', null, link(t('paidOff'), act('close')))];
    },
    sent: () => [h('p', null, t('paidSent')), p.sent_ref ? h('p.fine', null, `${t('paidRef')}: `, h('bdi', { dir: 'ltr' }, p.sent_ref)) : null, phone],
    received: () => [h('p', null, t('paidThanks')), given(), see()],
  }, keeper = {
    asked: () => { const all = h('input', { name: 'amount', inputMode: 'decimal', dir: 'ltr', maxLength: 12, placeholder: '0', autocomplete: 'off' }); return [h('p', null, t('paidWants', { n: p.payer_name })), h('form.fields', { noValidate: true, onsubmit: act('price', () => number(all.value) > 0 ? { amount: number(all.value).toFixed(2) } : bad(say, t('paidNoPrice'), all)) }, field(t('paidPrice'), all), h('button.btn.wide', { type: 'submit' }, t('paidPriceGo'))), h('p.fine', null, t('paidAnswerBy', { t: by })), h('p.row', null, link(t('sorry'), act('close')))]; },
    agreed: () => [h('p', null, t('paidWaits', { n: p.payer_name, t: by })), money_(), h('p.row', null, link(t('sorry'), act('close')))],
    sent: () => [h('p', null, t('paidSaid', { n: p.payer_name, w: t(`payBy.${p.sent_way}`) })), p.sent_ref ? h('p.fine', null, `${t('paidRef')}: `, h('bdi', { dir: 'ltr' }, p.sent_ref)) : null, h('p.fine', null, t('paidLook')), money_(), h('p.row', null, link(t('paidMissing'), act('missing')), sure(t('paidBackSure'), t('paidBack'), act('close')))],
    received: () => left <= 0 ? [h('p', null, t('paidDone'))] : [given(), over ? [h('p', null, t('paidLeft', { n: left })), h('form.fields', { noValidate: true, onsubmit: act('again', gift) }, dates(), h('button.btn.wide', { type: 'submit' }, t('paidAgain')))] : see(), h('p.row', null, sure(t('paidBackSure'), t('paidBack'), act('close')))],
  };
  function money_() { return h('form.fields', { noValidate: true, onsubmit: act('received', gift) }, p.needs_dates ? [h('p.fine', null, t('paidDates')), dates()] : h('p.fine', null, t('paidSame')), h('button.btn.wide', { type: 'submit' }, t('paidGot'))); }

  const line = (k, v) => v ? h('div', null, h('dt', null, k), h('dd', null, v)) : null, waits = !shop && (p.state === 'asked' || p.state === 'sent'), pause = demo ? 2500 : 8000;
  const box = h('div.paid', null, h('h2', null, named(p)), h('p.sub', null, t(`paidState.${p.state === 'closed' ? p.end_reason : `${p.side}_${p.state}`}`)),
    h('dl.facts', null, shop ? line(t('paidWho'), p.payer_name) : line(t('paidShopIs'), p.provider.name), line(t('sum'), p.amount && money(p.amount)), line(t('paidNote'), p.note)),
    p.state === 'closed' ? h('p', null, t(`paidEnd.${p.side}_${p.end_reason}`)) : (shop ? keeper : payer)[p.state]().flat().filter(Boolean), p.invoice ? h('p.row', null, h('a.link', { href: `#bill=${p.invoice.id}` }, t(`billSee.${p.invoice.document}`))) : null, demo && waits ? h('p.dev', null, t('paidDemo')) : null, say, h('p.row', null, all_(p.side)));
  open([box], { shut: at.home }); if (waits) watch = setTimeout(async function look() { if (!box.isConnected || !$('#sheet').open) return; const now = document.visibilityState === 'visible' ? await get(`/paid/${p.id}`).catch(() => null) : null; if (!box.isConnected) return; if (now && now.state !== p.state) { draw(at, now); return at.done(); } watch = setTimeout(look, pause); }, pause);
}

/** What I paid for, and what people want to pay for at my shop. */
export async function all(at, side = 'payer') {
  if (!user()) return door(() => all(at, side)); const tabs = h('div.seg', { role: 'group', hidden: true }, ['payer', 'shop'].map((k) => h('button', { type: 'button', 'aria-pressed': k === side, onclick: () => { location.hash = k === 'shop' ? 'paid=shop' : 'paid'; } }, t(k === 'shop' ? 'paidShop' : 'paidMine')))), box = h('div', null, h('p.fine', null, t('loading')));
  open([h('h2', null, t('paidH')), h('p.sub', null, t('paidP')), tabs, box], { shut: at.home });
  try {
    const [{ items }, me] = await Promise.all([get('/paid', { side, limit: 50 }), get('/users/me')]), shops = (me.providers ?? []).filter((s) => s.kind !== 'individual' && s.name); tabs.hidden = !shops.length && side === 'payer';
    box.replaceChildren(items.length ? h('ul.plainlist', null, items.map((p) => h('li', null, h('a.rowbtn', { href: `#paid=${p.id}` }, h('b', null, named(p)), h('span', null, t(`paidState.${p.state === 'closed' ? p.end_reason : `${p.side}_${p.state}`}`)))))) : h('p.sub', null, t(side === 'shop' ? 'paidNoneShop' : 'paidNone')));
    if (side === 'shop') for (const s of shops.filter((s) => s.role === 'owner')) { const part = h('section'); box.append(part); get(`/providers/${s.id}`).then((p) => accounts(part, p, shops.length > 1), (e) => part.append(h('p.fine', null, wrong(e)))); }
  } catch (e) { box.replaceChildren(h('p', null, wrong(e))); }
}

/** Where people send the money. Numbers of accounts only: a card's number or a password has no place here. */
function accounts(part, p, many) {
  const list = p.pay_to ?? [], say = h('p.fine', { role: 'alert' }), save = async (next, b) => { b.disabled = true; try { accounts(part, await put(`/providers/${p.id}`, 'PATCH', { pay_to: next.map(({ service, label, account, holder }) => ({ service, label, account, holder })) }), many); } catch (e) { b.disabled = false; oops(say, e); if (e.code === 'VALIDATION_ERROR') say.textContent = t('accWrong'); } };
  const kind = h('select', { name: 'service', onchange: () => { named_.hidden = kind.value === 'sham_cash'; } }, WAYS.map((w) => h('option', { value: w }, t(`payBy.${w}`)))), input = (name, set) => h('input', { name, autocomplete: 'off', ...set }), label = input('label', { maxLength: 60 }), account = input('account', { maxLength: 60, dir: 'ltr' }), holder = input('holder', { maxLength: 80, value: '' });
  const named_ = field(t('accLabel'), label), form = h('form.fields', { hidden: true, noValidate: true, onsubmit: (e) => { e.preventDefault(); say.className = 'fine'; say.textContent = ''; if (account.value.trim().length < 4) return bad(say, t('accNeed'), account); save([...list, { service: kind.value, label: kind.value === 'sham_cash' ? null : label.value.trim() || null, account: account.value.trim(), holder: holder.value.trim() || null }], e.submitter); } }, field(t('accKind'), kind), named_, field(t('accNumber'), account), field(t('accHolder'), holder), h('button.btn', { type: 'submit' }, t('accAdd'))); named_.hidden = true;
  const more = h('button.link', { type: 'button', onclick: () => { form.hidden = false; more.hidden = true; kind.focus(); } }, t('accNew'));
  part.replaceChildren(h('h3', null, many ? `${t('accH')} · ${p.name}` : t('accH')), h('p.fine', null, t('accP')), p.trust?.verified === false ? h('p.fine', null, t('accWait')) : '', list.length ? h('ul.pays', null, list.map((a) => h('li', null, h('b', null, way(a)), a.holder ? h('span', null, a.holder) : null, h('bdi', { dir: 'ltr' }, a.account), h('button.link', { type: 'button', onclick: (e) => save(list.filter((x) => x !== a), e.currentTarget) }, t('accOut'))))) : '', list.length < 4 ? more : '', form, say);
}
