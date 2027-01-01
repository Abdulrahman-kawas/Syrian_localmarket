// Invoices: what was paid for, as a sheet to keep, and who took it out when (docs/CONTRACT.md, section 27).
// The server writes one by itself after every paid handover. Here they are listed, downloaded and checked.
import { get, post, put, user } from './api.js';
import { h, t, lang, day, money, wrong, beside } from './ui.js';
import { amount } from './units.js';
import { open, door } from './page.js';

const called = (b) => t(`bill.${b.document}`), field = (label, control) => h('label.field', null, h('span', null, label), control);
const list_ = (side) => h('a.link', { href: side === 'seller' ? '#bills=sold' : '#bills' }, t('bills'));
const line = (k, ...v) => h('div', null, h('dt', null, k), h('dd', null, ...v));
/** The day and the minute in Syria. */
const on = (iso) => day(new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Damascus' }).format(new Date(iso)), true), clock = (iso) => new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Damascus', hour: '2-digit', minute: '2-digit' }).format(new Date(iso));
const num = (n) => h('bdi', { dir: 'ltr' }, n);

/** What I bought, and what people bought from me. */
export async function all(at, side = 'buyer') {
  if (!user()) return door(() => all(at, side)); const sold = side === 'seller', box = h('div', null, h('p.fine', null, t('loading')));
  const tabs = h('div.seg', { role: 'group' }, ['buyer', 'seller'].map((k) => h('button', { type: 'button', 'aria-pressed': k === side, onclick: () => { location.hash = k === 'seller' ? 'bills=sold' : 'bills'; } }, t(k === 'seller' ? 'billsSold' : 'billsMine'))));
  open([h('h2', null, t('bills')), h('p.sub', null, t('billsP')), tabs, box, h('p.row', null, h('a.link', { href: '#receipt' }, t('receiptH')))], { shut: at.home });
  try {
    const rows = h('ul.plainlist'), more = h('button.btn.line.wide', { type: 'button', hidden: true, onclick: () => next().catch(() => {}) }, t('billsMore')); let cursor = null;
    const row = (b) => h('li', null, h('a.rowbtn.bill', { href: `#bill=${b.id}` }, h('span.words', null, h('b', null, beside(b.title, sold ? b.buyer_name : b.seller.name)), h('small', null, called(b), ' ', num(b.number), ` · ${on(b.issued_at)}`)), h('span', null, b.voided_at ? h('s', null, money(b.total)) : money(b.total), b.voided_at ? h('small.bad', null, ` ${t('billVoid')}`) : null)));
    const next = async () => { const p = await get('/invoices', { side, limit: 20, cursor }); cursor = p.next_cursor; rows.append(...p.items.map(row)); more.hidden = !p.has_more; return p.items.length; };
    const [n, me] = await Promise.all([next(), get('/users/me')]), shops = (me.providers ?? []).filter((s) => s.name && s.kind !== 'individual' && s.role === 'owner');
    box.replaceChildren(n ? rows : h('p.sub', null, t(sold ? 'billsNoneSold' : 'billsNone')), more);
    if (!sold) box.append(mine_(me.bill_to)); else for (const s of shops) { const part = h('section'); box.append(part); get(`/providers/${s.id}`).then((p) => shop(part, p, shops.length > 1), (e) => part.append(h('p.fine', null, wrong(e)))); }
  } catch (e) { box.replaceChildren(h('p', null, wrong(e))); }
}

/** A few lines for the head of the sheet. Empty ones are left out of it. */
function lines(title, text, fields, save) {
  const say = h('p.fine', { role: 'status' }), inputs = fields.map(([name, label, value, max, set]) => [name, label, h('input', { name, maxLength: max, autocomplete: 'off', value: value ?? '', ...set })]);
  const form = h('form.fields', { noValidate: true, onsubmit: async (e) => {
    e.preventDefault(); const b = e.submitter; b.disabled = true; say.className = 'fine'; say.textContent = '';
    try { await save(Object.fromEntries(inputs.map(([name, , x]) => [name, x.value.trim() || null]))); say.textContent = t('billKept'); } catch (x) { say.textContent = wrong(x); say.classList.add('bad'); } b.disabled = false;
  } }, inputs.map(([, label, x]) => field(label, x)), h('button.btn.line', { type: 'submit' }, t('keepIt')));
  return [h('h3', null, title), h('p.fine', null, text), form, say];
}
const mine_ = (v) => h('section', null, lines(t('billNameH'), t('billNameP'), [['name', t('billName'), v?.name, 120, { minLength: 2 }], ['tax_no', t('billTax'), v?.tax_no, 40, { dir: 'ltr' }]], (x) => put('/users/me', 'PATCH', { bill_to: x.name ? x : null })));
const shop = (part, p, many) => part.replaceChildren(...lines(many ? `${t('billShopH')} · ${p.name}` : t('billShopH'), t('billShopP'), [['legal_name', t('billLegal'), p.billing?.legal_name, 120], ['register_no', t('billReg'), p.billing?.register_no, 40, { dir: 'ltr' }], ['tax_no', t('billTax'), p.billing?.tax_no, 40, { dir: 'ltr' }]], (x) => put(`/providers/${p.id}`, 'PATCH', { billing: x })));

/** One of them: what is on it, the sheet in both languages, and who took it out when. */
export async function one(at, id) {
  if (!user()) return door(() => one(at, id)); let b; try { b = await get(`/invoices/${id}`); } catch (e) { return open([h('h2', null, t('bills')), h('p', null, e.code === 'NOT_FOUND' ? t('billGone') : wrong(e)), list_()], { shut: at.home }); }
  const say = h('p.fine', { role: 'status' }), pulls = h('div'), history_ = (x) => pulls.replaceChildren(h('h3', null, t('billPulls')), x.pulls.length ? h('ul.pulls', null, x.pulls.map((p) => h('li', null, h('b', null, h('bdi', null, p.name)), h('span', null, `${on(p.at)}${t('comma')}${clock(p.at)}`), h('small', null, t(`billIn.${p.lang}`))))) : h('p.fine', null, t('billNoPulls')), x.pulls_count > x.pulls.length ? h('p.fine', null, t('billMore', { n: x.pulls_count - x.pulls.length })) : '');
  const take = (l, style) => h(style, { type: 'button', onclick: async (e) => {
    const go = e.currentTarget; go.disabled = true; say.className = 'fine'; say.textContent = t('billWait');
    try {
      const url = URL.createObjectURL(await post(`/invoices/${id}/pdf?lang=${l}`)), a = h('a', { href: url, download: `lamma-${b.document}-${b.number}-${l}.pdf` }); document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 6e4);
      say.textContent = t('billDid'); get(`/invoices/${id}`).then(history_).catch(() => {});
    } catch (x) { say.textContent = wrong(x); say.classList.add('bad'); } go.disabled = false;
  } }, t(`billTake.${l}`));
  history_(b); const other = lang === 'ar' ? 'en' : 'ar';
  open([h('div.paid', null, h('h2', null, called(b), ' ', num(b.number)), b.voided_at ? h('p.bad', { role: 'note' }, t(`billVoided.${b.void_reason}`)) : null,
    h('dl.facts', null, line(t('billFrom'), b.seller.name), line(t('billTo'), b.buyer_name), line(t('billWhat'), beside(b.title, amount(b.quantity, b.unit_label)), b.source === 'paid' ? h('small', null, ` ${t('paidFor')}`) : null), line(t('sum'), money(b.total)), line(t('billDay'), `${on(b.issued_at)}${t('comma')}${clock(b.issued_at)}`)),
    h('p.row', null, take(lang, 'button.btn'), take(other, 'button.btn.line')), say, pulls, h('p.row', null, b.claim_id && b.side === 'buyer' ? h('a.link', { href: `#claim=${b.claim_id}` }, t('billRecord')) : b.paid_id ? h('a.link', { href: `#paid=${b.paid_id}` }, t('paidH')) : null, list_(b.side)))], { shut: at.home });
}

/** For whoever holds a sheet, with or without an account: is it real, and is it still good? */
export async function check(at, code = '') {
  const input = h('input', { name: 'code', value: code.replace(/(.{4})(?=.)/g, '$1 '), dir: 'ltr', required: true, minLength: 16, maxLength: 24, autocomplete: 'off', autocapitalize: 'characters', spellcheck: false, placeholder: 'XXXX XXXX XXXX XXXX' }), box = h('div.found', { role: 'status' });
  const look = async () => {
    const typed = input.value.replace(/[\s-]/g, ''); if (typed.length < 16) { box.replaceChildren(h('p.bad', null, t('receiptShort'))); return input.focus(); }
    box.replaceChildren(h('p.fine', null, t('loading')));
    try {
      const b = await get(`/public/invoices/${encodeURIComponent(typed)}`);
      box.replaceChildren(h('p', null, h(b.voided_at ? 'span.mark.no' : 'span.mark.ok', null, t(b.voided_at ? 'receiptVoid' : 'receiptOk', { d: called(b) }))), b.voided_at ? h('p.fine', null, t(`billVoided.${b.void_reason}`)) : '', h('dl.facts', null, line(called(b), num(b.number)), line(t('billFrom'), b.seller_name), line(t('sum'), money(b.total)), line(t('billDay'), on(b.issued_at))), h('p.fine', null, t('receiptSame')));
    } catch (e) { box.replaceChildren(h('p.bad', null, e.code === 'NOT_FOUND' ? t('receiptNone') : wrong(e))); }
  };
  open([h('h2', null, t('receiptH')), h('p.sub', null, t('receiptP')), h('form.fields', { noValidate: true, onsubmit: (e) => { e.preventDefault(); look(); } }, field(t('receiptCode'), h('span.say-it', null, input, h('button.btn', { type: 'submit' }, t('receiptGo'))))), box], { shut: at.home }); if (code) look();
}
