// The bell: what happened to me, in words, and the way there (docs/CONTRACT.md, section 11).
import { get, post, user } from './api.js';
import { h, t, when, wrong, beside } from './ui.js';
import { open, door, talk } from './page.js';

const rest = (d) => d.count > 1 ? `${t('comma')}${d.count === 2 ? t('plusOne') : t('plusMore', { n: d.count - 1 })}` : '';
/** What a shop has put up, without its name. */
export const what = ({ data: d }) => `\u2068${d.title}\u2069${rest(d)}`;
/** In words. What people wrote themselves, a name or a title, keeps its own direction. */
export function text({ type, data: d }) {
  const o = Object.fromEntries(Object.entries(d).map(([k, v]) => [k, typeof v === 'string' ? `\u2068${v}\u2069` : v])); let key = type;
  if (type === 'verification_result') { o.name ??= t('me'); key = d.state === 'rejected' ? d.move ? 'stayed' : 'refused' : d.move ? 'moved' : 'verified'; }
  else if (type === 'turn_ready') key = d.state === 'reserved' ? 'turn_ready' : 'turn_asked'; else if (type === 'shipping') { key = `shipping_${d.state}`; o.company = `\u2068${d[`company_${document.documentElement.lang}`] ?? d.company_ar}\u2069`; } else if (type === 'paid_shop' || type === 'paid_payer') key = `${type}_${d.state}`;
  const own = d[`note_${document.documentElement.lang}`];
  return [t(`notices.${key}`, o) ?? '', type === 'shop_news' ? rest(d) : '', own ? ` ${own}` : ''].join('');
}
/** Where it leads on this page, or nothing. */
export function way({ type, data: d }) {
  if (type === 'shop_news') return d.count > 1 ? `#shop=${d.provider_id}` : `#offer=${d.listing_id}`;
  if (['claim_new', 'claim_awaiting', 'wait_new'].includes(type) || (type === 'shipping' && d.state === 'changed')) return `#who=${d.listing_id}`;
  if (type === 'paid_shop') return '#paid=shop'; if (type === 'paid_payer') return `#paid=${d.paid_id}`;
  if (type === 'phone_moved') return 'account.html'; if (type.startsWith('food_')) return '#mine';
  return d.claim_id ? `#claim=${d.claim_id}` : d.listing_id ? `#offer=${d.listing_id}` : null;
}
const back = () => { if (location.hash === '#news') dispatchEvent(new HashChangeEvent('hashchange')); else location.hash = 'news'; };
/** Follow a notice: a message opens its conversation, everything else has an address. */
export const go = (n) => { if (n.type === 'message_new') talk({ id: n.data.conversation_id }, beside(n.data.name, n.data.title), back); else if (way(n)) location.href = way(n); };

export async function list(at) {
  if (!user()) return door(() => { location.hash = 'news'; list(at); }); let next = null, gone = false;
  const rows = h('ul.plainlist'), box = h('div', null, h('p.fine', null, t('loading'))), more = h('button.btn.line.wide', { type: 'button', hidden: true, onclick: () => fill() }, t('bellOld'));
  open([h('h2', null, t('bell')), box, h('p.row', null, h('a.link', { href: '#alerts' }, t('tellSet')))], { shut: at.home, left: () => { gone = true; } });
  const row = (n) => { const inner = [h('span.words', null, h('span', null, text(n)), h('small', null, when(n.created_at))), n.read ? null : h('b.dot.new', { role: 'img', 'aria-label': t('isNew') })]; return h('li', null, n.type === 'message_new' ? h('button.rowbtn.told', { type: 'button', onclick: () => go(n) }, inner) : way(n) ? h('a.rowbtn.told', { href: way(n) }, inner) : h('div.rowbtn.told', null, inner)); };
  async function fill() {
    try {
      const page = await get('/users/me/notices', { limit: 20, cursor: next }); if (gone) return; const first = !rows.children.length;
      rows.append(...page.items.map(row)); next = page.has_more ? page.next_cursor : null; more.hidden = !next; box.replaceChildren(rows.children.length ? rows : h('p.sub', null, t('bellNone')), more);
      if (first && page.items.some((n) => !n.read)) { await post('/users/me/notices/read', { up_to_id: page.items[0].id }); at.seen(); }
    } catch (e) { if (!gone) box.append(h('p', null, wrong(e))); }
  }
  await fill();
}
