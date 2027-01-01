// The account's own page: sign in, sign up the first time (#new), and, for whoever is in, their page.
import { get, post, put, user, onSession, setUser, signOut, demo } from './api.js';
import { $, $$, h, t, lang, setLang, when, root, wrong } from './ui.js';
import { wheat } from './wheat.js';
import { ornament } from './ornament.js';
import { signing, ticket, forget, busy, codeField, typedCode, shownCode, nameFields, placeField } from './door.js';

const main = $('#main'); let config = null, bye = '', view = 0, came = ticket();
const STAR = '<svg viewBox="-12 -12 24 24" aria-hidden="true"><path fill="currentColor" d="M0-12L3.5-8.5H8.5V-3.5L12 0L8.5 3.500V8.500H3.500L0 12L-3.500 8.500H-8.500V3.500L-12 0L-8.500-3.500V-8.500H-3.500Z"/></svg>';
const SIGHTS = [['deir', 507], ['bosra', 522], ['tartus', 494], ['hama', 470], ['aleppo', 357], ['damascus', 345], ['palmyra', 479], ['homs', 516], ['raqqa', 117], ['latakia', 256]];  // as at the end of the first page
const tab = (to, on, key) => h('a', { href: to, 'aria-current': on ? 'page' : null }, t(key));

function outside() {
  const fresh = location.hash === '#new', box = h('div.door'), tabs = h('nav.ways', null, tab('#in', !fresh, 'enter'), tab('#new', fresh, 'newTab')), note = bye ? h('p.dev', { role: 'status' }, bye) : null; bye = '';
  const both = h('div.both', null, h('section.form', null, tabs, note, box), h('aside.say-so', null, h('h2', null, t('asideH')), h('ul', null, t('aside').map((x) => h('li', null, x)))));
  if (main.className === 'enter') $('.both').replaceWith(both); else { main.className = 'enter'; main.replaceChildren(wheat(), ornament({ cut: true }), both, h('div.gather', { 'aria-hidden': 'true' }, h('div.row', null, SIGHTS.map(([n, w]) => h('img', { src: `sight/${n}.webp`, alt: '', width: w, height: 320 }))))); }
  const go = came; came = null; signing({ config: () => config, fresh, go, show: (kids) => { box.replaceChildren(...kids.flat().filter(Boolean)); const top = $('h2', box); if (top) top.outerHTML = top.outerHTML.replace(/h2/g, 'h1'); return box; }, done: () => { history.replaceState(null, '', location.pathname); draw(); scrollTo(0, 0); } });
}

async function inside() {
  const now = ++view; if (main.className !== 'mypage') { main.className = 'mypage'; main.replaceChildren(h('p.fine', null, t('loading'))); }
  let u; try { u = await get('/users/me'); } catch (e) { if (now !== view || !user()) return; main.replaceChildren(h('p', null, wrong(e)), h('button.btn', { type: 'button', onclick: inside }, t('retry'))); return; }
  if (now !== view) return; setUser({ first_name: u.first_name, last_name: u.last_name, governorate: u.governorate });
  const star = h('span.star', { 'aria-hidden': 'true' }), fact = (n, k) => h('div', null, h('dt', null, t(k)), h('dd', null, String(n ?? 0)));
  star.innerHTML = STAR; star.append(h('b', null, [...u.first_name][0] ?? ''));

  const say = h('p.fine', { role: 'status' }), locked = !!u.alias_change_from;
  const f = h('form.fields', { onsubmit: (e) => busy(e, f, say, async () => {
    const v = (n) => f.elements[n].value.trim(), patch = { first_name: v('a'), last_name: v('b'), locale: lang, ...(v('g') ? { governorate: v('g') } : {}), ...(v('p') !== (u.phone ?? '') ? { phone: v('p') || null } : {}), ...(v('n') !== (u.alias ?? '') ? { alias: v('n') || null } : {}) };
    u = await put('/users/me', 'PATCH', patch); setUser({ first_name: u.first_name, last_name: u.last_name, governorate: u.governorate }); await inside(); $('.kept').textContent = t('kept');
  }) }, h('div.pairs', null, nameFields(u)), placeField(u.governorate),
  h('label', null, t('alias'), h('input', { name: 'n', minLength: 2, maxLength: 30, autocomplete: 'off', value: u.alias ?? '' }), h('small', null, locked ? t('aliasFrom', { t: when(u.alias_change_from) }) : t('aliasP'))),
  h('label', null, t('mobile'), h('input', { name: 'p', type: 'tel', inputMode: 'tel', autocomplete: 'tel', maxLength: 40, dir: 'ltr', value: u.phone ?? '', placeholder: '09…' }), h('small', null, t('mobileP'))),
  h('button.btn', { type: 'submit' }, t('keepIt')));

  const gone = h('div'); const ask = () => gone.replaceChildren(h('p.sub', null, t('goodbyeP')), h('button.link', { type: 'button', onclick: goodbye }, t('goodbyeGo')));
  async function goodbye(e) {
    const say2 = h('p.fine', { role: 'status' }), b = e.target; if (u.live_claims) { gone.replaceChildren(h('p.sub', null, t('goodbyeBusy'))); return; }
    b.after(say2); const sent = await busy(null, gone, say2, () => post('/auth/email/start', { email: u.email, locale: lang })); if (!sent) return;
    const g = h('form.fields', { onsubmit: (x) => busy(x, g, say2, async () => { await put('/users/me', 'DELETE', { code: typedCode(g) }); bye = t('goodbyeDone'); forget(); await signOut(); }) }, codeField(), shownCode(sent.dev_code, () => g, false), h('p.row', null, h('button.btn.line', { type: 'submit' }, t('goodbyeYes')), h('button.link', { type: 'button', onclick: ask }, t('goodbyeNo'))));
    gone.replaceChildren(h('p.sub', null, t('goodbyeCode', { email: u.email })), g, say2); g.elements.c.focus();
  }
  ask();
  const shops = (u.providers ?? []).filter((p) => p.name);
  main.replaceChildren(
    h('section.hi', null, star, h('div', null, h('h1', null, t('hello', { n: u.first_name })), h('p.sub', null, h('span', { dir: 'ltr' }, u.email ?? u.phone ?? ''), u.verified ? h('span.mark.ok', null, t('verified')) : null)), h('dl.count', null, fact(u.live_claims, 'openNow'), fact(u.completed_pickups, 'got'), fact(u.completed_handovers, 'gave'))),
    h('nav.go-to', null, h('a.btn', { href: 'offers.html#mine' }, t('mine')), h('a.btn.line', { href: 'offers.html#news' }, t('bell'), u.unread_notices ? h('b.dot', { title: t('bellN', { n: u.unread_notices }) }, u.unread_notices) : null), h('a.btn.line', { href: 'offers.html#alerts' }, t('alertsH')), h('a.btn.line', { href: 'offers.html#offers' }, t('myOffers')), h('a.btn.line', { href: 'offers.html#chats' }, t('chatsH'), u.unread_messages ? h('b.dot', { title: t('unread', { n: u.unread_messages }) }, u.unread_messages) : null), h('a.btn.line', { href: 'offers.html#bills' }, t('bills')), h('a.btn.line', { href: 'offers.html#paid' }, t('paidH')), h('a.btn.line', { href: 'offers.html' }, t('title')), h('a.btn.line', { href: 'offers.html#help' }, t('askAll')), h('a.btn.line', { href: 'index.html#talk' }, t('talk'))),
    h('div.two', null, h('section', null, h('h2', null, t('dataH')), f, say, h('p.kept.fine', { role: 'status' })),
      h('div', null, h('section', null, h('h2', null, t('myShops')), shops.length ? h('ul.plainlist', null, shops.map((p) => h('li.shop', null, h('b', null, p.name), h('span', null, t(`shopKinds.${p.kind}`) ?? '')))) : h('p.sub', null, t('noShopsMine')), h('p.row', null, h('a.btn.line', { href: 'offers.html#add' }, t('addShop')))),
        h('section', null, h('button.btn.line', { type: 'button', onclick: () => signOut() }, t('outH'))), u.email ? h('section', null, h('h2', null, t('goodbyeH')), gone) : null)));
}

function draw() {
  root.lang = lang; root.dir = lang === 'ar' ? 'rtl' : 'ltr'; document.title = `${t('name')}: ${t(user() ? 'me' : location.hash === '#new' ? 'newTab' : 'enter')}`;
  for (const e of $$('[data-t]')) e.textContent = t(e.dataset.t); $('#lang').lang = t('otherLang'); if ($('#demo')) $('#demo').hidden = !demo; showMode();
  if (came && came.email === user()?.email) came = null; if (user() && !came) inside(); else { view++; outside(); }
}
$('#lang').addEventListener('click', () => { setLang(lang === 'ar' ? 'en' : 'ar'); spread(draw); });
addEventListener('hashchange', () => { came = ticket() ?? came; if (came || !user()) draw(); });
let was = !!user(); onSession((u) => { if (!!u === was) return; was = !!u; if (!u) draw(); });
get('/config').then((c) => { config = c; }).catch(() => {}).finally(draw);
