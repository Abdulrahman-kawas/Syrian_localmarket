// Somebody else keeps it and hands it over: a neighbour, a friend's shop (docs/CONTRACT.md, section 25).
// They have no account. The giver sends them a link, and this page shows who comes for what and takes the number.
import { get, post } from './api.js';
import { h, t, when, pic, money, wrong } from './ui.js';
import { howMuch, amount } from './units.js';
import { open } from './page.js';

const address = (link) => `${location.origin}${location.pathname}#keep=${link}`;

/** For the giver: the link, to copy or to send. */
export function box(o) {
  const { name, link } = o.keeper, say = h('p.fine', { role: 'status' }), text = t('keepMsg', { n: name, o: o.title });
  const copy = async (b) => { try { await navigator.clipboard.writeText(address(link)); b.textContent = t('copied'); } catch { say.replaceChildren(h('bdi', { dir: 'ltr' }, address(link))); } };
  return h('div.queue', null, h('p', null, h('b', null, t('keepH', { n: name }))), h('p.fine', null, t('keepP')),
    h('p.row', null, navigator.share ? h('button.btn', { type: 'button', onclick: () => navigator.share({ text, url: address(link) }).catch(() => {}) }, t('keepSend')) : h('a.btn', { href: `https://wa.me/?text=${encodeURIComponent(`${text} ${address(link)}`)}`, target: '_blank', rel: 'noopener' }, t('keepWa')), h('button.btn.line', { type: 'button', onclick: (e) => copy(e.currentTarget) }, t('share'))), say);
}

/** For whoever keeps it. */
let watch = 0;
export async function page(at, link) {
  clearTimeout(watch); let p; try { p = await get(`/keeper/${encodeURIComponent(link)}`); } catch (e) { return open([h('h2', null, t('title')), h('p', null, e.code === 'NOT_FOUND' ? t('keepGone') : wrong(e))], { shut: at.home }); }
  const list = h('ul.plainlist'), count = h('p.fine', { role: 'status' }), rows = new Map();
  const row = (c) => {
    const say = h('p.fine', { role: 'alert' }), number = h('input', { inputMode: 'numeric', dir: 'ltr', required: true, minLength: 4, maxLength: 7, autocomplete: 'off', placeholder: '0000' }), li = h('li.ask');
    const give = async (e) => { e.preventDefault(); say.className = 'fine'; say.textContent = ''; e.submitter.disabled = true; try { const now = await post(`/keeper/${encodeURIComponent(link)}/handover`, { client_event_id: crypto.randomUUID(), claim_id: c.claim_id, number: number.value.replace(/[٠-٩]/g, (d) => d.charCodeAt(0) - 1632).replace(/\D/g, '') }); rows.delete(c.claim_id); li.replaceChildren(h('p', null, t('doneGiven'))); setTimeout(() => { li.remove(); draw(now); }, 2500); } catch (x) { e.submitter.disabled = false; say.textContent = wrong(x); say.classList.add('bad'); } };
    li.append(h('p', null, h('b', null, h('bdi', null, c.first_name)), ' · ', amount(c.quantity, p.unit_label)), h('p.sub', null, `${c.total_price ? t('keepPays', { n: money(c.total_price) }) : t('keepFree')} · ${t('until', { t: when(c.until) })}`),
      h('form.fields', { onsubmit: give }, h('label.field', null, h('span', null, t('theirNumber')), h('span.say-it', null, number, h('button.btn', { type: 'submit' }, t('given'))))), say); return li;
  };
  // Whoever is there already keeps their row, and what is being typed into it.
  const draw = (now) => {
    const here = new Set(now.people.map((c) => c.claim_id)); for (const [id, li] of rows) if (!here.has(id)) { li.remove(); rows.delete(id); } for (const c of now.people) if (!rows.has(c.claim_id)) { const li = row(c); rows.set(c.claim_id, li); list.append(li); }
    none.hidden = rows.size > 0; count.textContent = now.handed ? t('keepHanded', { n: howMuch(now.handed, now.unit_label) || now.handed }) : '';
  };
  const none = h('p.sub', null, t('keepNone'));
  open([h(p.image ? 'div.pair.keep' : 'div.keep', null, p.image ? pic(p, { width: 480, height: 360 }) : null, h('div', null, h('h2', null, p.title), h('p.sub', null, t('keepHi', { n: p.keeper_name, g: p.giver_name })), h('p', null, t('keepHow')), list, none, count, h('p.fine', null, `${t('from', { t: when(p.pickup_start) })} ${t('till', { t: when(p.pickup_end) })}`)))], { shut: at.home, name: p.image ? 'dish' : '' }); draw(p);
  watch = setTimeout(async function look() { if (!list.isConnected) return; if (document.visibilityState === 'visible') { const now = await get(`/keeper/${encodeURIComponent(link)}`).catch(() => null); if (!list.isConnected) return; if (now) draw(now); } watch = setTimeout(look, 15000); }, 15000);
}
