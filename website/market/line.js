// The line for an offer that somebody else has reserved, and all conversations in one place (docs/CONTRACT.md, section 24).
// Whoever is first gets what comes back, by itself. The shop sees who reserved and who waits, and writes to them from here.
import { get, post, put, user, demo } from './api.js';
import { h, t, when, pic, beside, wrong } from './ui.js';
import { open, door, talk, request } from './page.js';

const oops = (say, e) => { say.textContent = wrong(e); say.classList.add('bad'); };
const link = (text, onclick) => h('button.link', { type: 'button', onclick }, text);

/** On the page of an offer: until when it is reserved, how many wait, and my own place. `again` draws the offer anew. */
export function place(o, again) {
  const l = o.line, home = o.provider.kind === 'individual', say = h('p.fine', { role: 'status' });
  const act = (ask) => async (e) => { const b = e.currentTarget; b.disabled = true; try { await ask(); } catch (x) { if (x.code !== 'INVALID_STATE') { b.disabled = false; return oops(say, x); } } again(); };  // INVALID_STATE: it is free again
  const why = !l.place && !l.can_join && o.claim_block && o.claim_block.code !== 'ALREADY_TAKEN' ? wrong({ code: o.claim_block.code, details: o.claim_block }) : null;
  return h('div.queue', null, h('p', null, h('b', null, l.until ? t('lineTill', { t: when(l.until) }) : t('lineNow'))),
    l.place ? [h('p.mynumber', null, h('span', null, t('lineMine')), h('b', null, l.place)), h('p.fine', null, t('lineTell'), demo ? ` ${t('lineDemo')}` : ''), h('p.row', null, link(t('lineLeave'), act(() => put(`/listings/${o.id}/wait`, 'DELETE'))))]
      : [h('p.fine', null, t('lineIf')), h('p.fine', null, l.waiting ? t('lineN', { n: l.waiting }) : t('lineNone')), why ? h('p.sub', null, why) : null,
        ...(l.can_join ? [h('button.btn.wide', { type: 'button', onclick: act(() => post(`/listings/${o.id}/wait`)) }, t('lineTake')), h('p.fine', null, t(home ? 'lineSeesHome' : 'lineSees'))] : [])], say);
}

/** In "my pickups": the offers I wait for. */
export async function turns() {
  const { items } = await get('/listings/waiting'); if (!items.length) return [];
  return [h('h3', null, t('lineH')), h('ul.plainlist', null, items.map(({ listing: o, line: l }) => h('li', null, h('a.rowbtn', { href: `#offer=${o.id}` }, h('span.mini', null, pic(o)), h('b', null, o.title), h('span', null, `${t('lineMine')}: ${l.place}`)))))];
}

/** For the giver: everybody who reserved this offer and everybody who waits for it, each with a way to write. */
export async function people(at, id) {
  if (!user()) return door(() => people(at, id));
  let o, held, line; try { [o, held, line] = await Promise.all([get(`/listings/${id}`), get('/claims', { role: 'giver', state: 'open', limit: 50 }), get(`/listings/${id}/waits`)]); } catch (e) { return open([h('h2', null, t('who')), h('p', null, wrong(e))], { shut: at.home }); }
  const here = held.items.filter((c) => c.listing.id === id), back = () => people(at, id), until = here.map((c) => c.hold_expires_at).filter(Boolean).sort()[0], home = o.provider.kind === 'individual';
  const row = (w) => h('li.ask', null, h('p', null, h('b.nth', null, w.place), h('b', null, w.first_name), w.trust.verified ? h('i.ok', { title: t('verified') }, ' ✓') : null), h('p.sub', null, `${w.trust.deals ? t('deals', { n: w.trust.deals, p: w.trust.people }) : t('firstDeal')} · ${t('lineFrom', { t: when(w.since) })}`),
    w.can_write ? h('p.row', null, link(t('write'), () => talk(w.conversation_id ? { id: w.conversation_id } : { wait_id: w.id }, beside(w.first_name, o.title), back, { giver: true, draft: w.place === 1 && !w.conversation_id ? t(until ? 'lineSay' : 'lineSayNow', { n: w.first_name, o: o.title, t: until ? when(until) : '' }) : '' }))) : null);
  open([h('h2', null, o.title), h('h3', null, `${t('whoHeld')} (${here.length})`), here.length ? h('ul.plainlist', null, here.map((c) => request(c, back))) : h('p.sub', null, t('noHeld')),
    h('h3.next', null, `${t('lineH')} (${line.items.length})`), ...(line.items.length ? [h('p.fine', null, t(home ? 'linePHome' : 'lineP')), h('ul.plainlist', null, line.items.map(row))] : [h('p.sub', null, t('noLine'))]), h('p.row', null, h('a.link', { href: '#offers' }, t('myOffers')))], { shut: at.home });
}

/** Every conversation, the newest first, whichever side I am on. */
export async function chats(at) {
  if (!user()) return door(() => chats(at)); const box = h('div', null, h('p.fine', null, t('loading')));
  open([h('h2', null, t('chatsH')), box], { shut: at.home }); let next = null;
  const row = (c) => h('li', null, h('button.rowbtn.chat', { type: 'button', onclick: () => talk({ id: c.id, can_send: c.can_send }, beside(c.with.name, c.listing_title), () => chats(at), { giver: c.role === 'giver' }) },
    h('span.words', null, h('b', null, c.with.name), h('span.fine', null, t('about2', { o: c.listing_title })), c.last_message ? h('span.latest', null, c.last_message) : null), h('span.side-of', null, h('small', null, when(c.last_message_at)), c.unread_count ? h('b.dot', { title: t('unread', { n: c.unread_count }) }, c.unread_count) : null)));
  const list = h('ul.plainlist'), more = h('button.btn.line.wide', { type: 'button', hidden: true, onclick: () => fill() }, t('more'));
  async function fill() {
    try { const page = await get('/conversations', { limit: 20, cursor: next }); list.append(...page.items.map(row)); next = page.has_more ? page.next_cursor : null; more.hidden = !next; if (!list.isConnected) box.replaceChildren(list.children.length ? list : h('p.sub', null, t('noChats')), more); }
    catch (e) { box.append(h('p', null, wrong(e))); }
  }
  await fill();
}
