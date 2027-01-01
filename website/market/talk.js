// Talking: one conversation, all of them, and the switch that opens and closes the chat (docs/CONTRACT.md, sections 10 and 28).
import { get, post, put, user, demo } from './api.js';
import { h, t, when, wrong, beside } from './ui.js';
import * as live from './live.js';
import { open, door } from './page.js';

// ---------- sending: one after the other, kept until the server has it, sent again by itself when the net is back.
// The number goes along each time, so that a message that did arrive is not written twice.
let out = (live.waiting() || []).map((m) => ({ ...m, state: 'wait' })), busy = false, rest = 0, told = null, slow = 0;
const save = () => live.waiting(out.filter((m) => m.state !== 'bad').map(({ room, client_id, content, at, by }) => ({ room, client_id, content, at, by })));
const change = (m, done) => { save(); told?.(m, done); };
async function pump() {
  clearTimeout(rest); if (busy) return; busy = true;
  try {
    for (let m; (m = out.find((x) => x.state !== 'bad')) && user()?.id === m.by;) {
      m.state = 'going'; change(m);
      try { const done = await post(`/conversations/${m.room}/messages`, { client_id: m.client_id, content: m.content }); slow = 0; out = out.filter((x) => x !== m); change(m, done); }
      catch (e) {
        if (e.status && e.status < 500 && e.status !== 429) { m.state = 'bad'; m.why = e; change(m); continue; }
        for (const x of out) if (x.state !== 'bad') { x.state = 'wait'; change(x); } rest = setTimeout(pump, e.details?.retry_after ? e.details.retry_after * 1000 : Math.min(3e4, 2e3 * 2 ** slow++)); return;
      }
    }
  } finally { busy = false; }
}
const now = () => { if (out.length) { slow = 0; pump(); } };
addEventListener('online', now); live.on('line', ({ up }) => { if (up) now(); }); now();

// ---------- one conversation
const ASK = { line: 45e3, none: 6e3 };  // the line brings everything; asking is only for what it missed
export async function talk(at, about, title, back, { giver = false, draft = '' } = {}) {
  let id = about.id ?? null, next = null, readTo = '', mark = '', watch = 0, quiet = 0, here = false, types = false, gone = false; const seen = new Map();  // by number: what is on the screen
  const list = h('ol.talk', { tabIndex: 0, role: 'log', 'aria-live': 'polite', 'aria-relevant': 'additions', 'aria-label': t('chatOne') }), say = h('p.fine', { role: 'status' }), side = h('p.side-says', { role: 'status' }), shut = h('p.sub.shut', { hidden: true }), down = h('button.btn.small.down', { type: 'button', hidden: true, onclick: () => bottom() }, t('newDown'));
  const older = h('li.none', { hidden: true }, h('button.link', { type: 'button', onclick: () => before() }, t('olderOnes'))), none = h('li.none', { hidden: true }, t(giver || about.id ? 'firstMsg' : 'noMsgs')); list.append(older, none);
  const box = h('textarea', { name: 'm', required: true, maxLength: 1000, rows: draft ? 3 : 1, 'aria-label': t('msg'), placeholder: t('msg'), value: draft, oninput: () => { if (box.value.trim()) live.typing(); }, onkeydown: (e) => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && matchMedia('(hover: hover)').matches) { e.preventDefault(); f.requestSubmit(); } } });
  const f = h('form.say-it', { noValidate: true, onsubmit: async (e) => { e.preventDefault(); if (!id) await opening.catch(() => {}); const content = box.value.trim(); if (!content || !id || gone) return; box.value = ''; box.rows = 1; say.textContent = ''; const m = { room: id, client_id: crypto.randomUUID(), content, at: new Date().toISOString(), by: user().id, state: 'going' }; out.push(m); save(); mine(m); bottom(); pump(); } }, box, h('button.btn', { type: 'submit', onpointerdown: (e) => e.preventDefault() }, t('sendIt')));
  const visible = () => document.visibilityState === 'visible', low = () => list.scrollHeight - list.scrollTop - list.clientHeight < 90, bottom = () => { down.hidden = true; list.scrollTop = list.scrollHeight; };
  list.addEventListener('scroll', () => { if (low()) down.hidden = true; }, { passive: true });
  const status = () => { const k = !navigator.onLine || out.some((m) => m.room === id && m.state === 'wait') ? 'noNet' : types ? 'types' : here ? 'online' : ''; side.className = `side-says ${k}`; side.textContent = k ? t(k) : ''; };

  // Each message keeps its place and its element, so that nothing jumps and only what is new is read aloud.
  const row = (m) => h(m.mine ? 'li.me' : 'li', null, h('bdi', null, m.content), h('small', null, h('time', { dateTime: m.created_at }, when(m.created_at)), h('i')));
  const put1 = (m, first) => { const was = seen.get(m.client_id); if (was) { if (!was.m.id || was.m.state) { was.li.replaceWith(was.li = row(m)); was.m = m; } return false; } const li = row(m); seen.set(m.client_id, { m, li }); const after = first ? older.nextSibling : [...seen.values()].find((x) => x.m.state && x.li.isConnected)?.li ?? null; list.insertBefore(li, after === none ? none.nextSibling : after); return true; };
  function mine(m) {  // on its way
    const was = seen.get(m.client_id), li = h('li.me.on-way', null, h('bdi', null, m.content), h('small', null, m.state === 'bad' ? [h('i', null, t('notSent')), h('button.link', { type: 'button', onclick: () => { m.state = 'wait'; mine(m); pump(); } }, t('retry')), h('button.link', { type: 'button', onclick: () => { out = out.filter((x) => x !== m); save(); li.remove(); seen.delete(m.client_id); box.value ||= m.content; marks(); } }, t('takeBack'))] : h('i', null, t(m.state === 'wait' ? 'waitsNet' : 'onWay'))));
    if (was) was.li.replaceWith(li); else list.append(li); seen.set(m.client_id, { m, li }); marks();
  }
  /** Under the last of my messages: it arrived; under the last one that was read: read. */
  function marks() {
    const own = [...seen.values()].filter((x) => x.m.mine && x.m.id), last = own.at(-1), read = own.findLast((x) => x.m.id <= readTo);
    for (const x of own) { const k = x === read ? 'readIt' : x === last ? 'sentIt' : '', i = x.li.querySelector('i'), text = k && t(k); if (i.textContent !== text) i.textContent = text; x.li.classList.toggle('was-read', x === read); }
    none.hidden = seen.size > 0 || !older.hidden;
  }
  const look = () => { if (gone || !visible()) return; const last = [...seen.values()].findLast((x) => !x.m.mine && x.m.id)?.m.id; if (last && last > mark) { mark = last; post(`/conversations/${id}/read`).then(at.fresh).catch(() => { mark = ''; }); } };
  function stand({ can_send: can, closed_by: by, read_to: to }) {
    if (to && to > readTo) readTo = to; f.hidden = !can; shut.hidden = !!can; if (can) return;
    shut.replaceChildren(t(by === 'me' ? 'chatOffMe' : by === 'them' ? 'chatOffThem' : 'chatShut')); if (by === 'me') shut.append(' ', h('a.link', { href: '#chats', onclick: () => { if (location.hash === '#chats') back(); } }, t('chatTurnOn')));
  }
  async function fill() {
    const page = await get(`/conversations/${id}/messages`); if (gone) return; const stay = low(), first = !seen.size, items = [...page.items].reverse(), known = items.some((m) => seen.get(m.client_id)?.m.id);
    if (!first && !known && page.has_more) { for (const [k, x] of seen) if (x.m.id) { x.li.remove(); seen.delete(k); } }  // away for long: from the newest on
    if (first || !known) { next = page.has_more ? page.next_cursor : null; older.hidden = !next; }
    const fresh = items.filter((m) => put1(m)).some((m) => !m.mine); stand(page); marks(); if (stay || first) bottom(); else if (fresh) down.hidden = false; look();
  }
  async function before() {
    const b = older.firstChild; b.disabled = true; try { const page = await get(`/conversations/${id}/messages`, { cursor: next }), tall = list.scrollHeight - list.scrollTop; if (gone) return; for (const m of page.items) put1(m, true); next = page.has_more ? page.next_cursor : null; older.hidden = !next; marks(); list.scrollTop = list.scrollHeight - tall; } catch (e) { oops(e); } b.disabled = false;
  }
  const oops = (e) => { say.textContent = wrong(e); say.classList.add('bad'); }, fine = () => { say.textContent = ''; say.classList.remove('bad'); };
  const again = (soon) => { clearTimeout(watch); if (gone) return; watch = setTimeout(async () => { if (visible() && id) try { await fill(); fine(); } catch (e) { if (!user()) return oops(e); } again(); }, soon ?? (live.up() ? ASK.line : ASK.none)); };

  const stop = [
    live.on('message', ({ conversation_id: c, message: m }) => { if (c !== id) return; const stay = low(); if (!m.mine) { types = false; status(); } const fresh = put1(m); marks(); if (fresh && stay) bottom(); else if (fresh && !m.mine) down.hidden = false; look(); }),
    live.on('read', ({ conversation_id: c, read_to: to }) => { if (c === id && to > readTo) { readTo = to; marks(); } }),
    live.on('typing', ({ conversation_id: c }) => { if (c !== id) return; types = true; status(); clearTimeout(quiet); quiet = setTimeout(() => { types = false; status(); }, 4e3); }),
    live.on('open', ({ conversation_id: c, online }) => { if (c === id) { here = online; status(); } }), live.on('online', ({ conversation_id: c, online }) => { if (c === id) { here = online; if (!online) types = false; status(); } }),
    live.on('refresh', () => again(Math.random() * 600)), live.on('line', ({ up }) => { if (!up) here = types = false; status(); again(up ? 300 : undefined); }),
  ];
  const seeing = () => { if (visible()) again(0); }, net = () => status(); document.addEventListener('visibilitychange', seeing); addEventListener('online', net); addEventListener('offline', net);
  const left = () => { gone = true; live.enter(null); told = null; stop.forEach((x) => x()); clearTimeout(watch); clearTimeout(quiet); document.removeEventListener('visibilitychange', seeing); removeEventListener('online', net); removeEventListener('offline', net); };
  open([h('h2', null, t(giver || about.id ? 'chatOne' : 'chat')), h('p.sub', null, title), side, demo ? h('p.dev', null, t('demoChat')) : null, h('div.talking', null, list, down), shut, f, say, h('p.row', null, h('button.link', { type: 'button', onclick: back }, t('back')))], { shut: at.home, left, name: 'chatbox' });
  told = (m, done) => { if (m.room !== id) return; status(); if (done) { seen.get(m.client_id) ? put1({ ...done, mine: true }) : 0; marks(); return; } if (m.why && m.state === 'bad') { oops(m.why); if (m.why.code === 'CHAT_CLOSED' || m.why.code === 'CHAT_NOT_OPEN') again(0); } mine(m); };
  status(); const opening = id ? null : post('/conversations', about);
  try { id ??= (await opening).id; if (gone) return; live.enter(id); await fill(); } catch (e) { if (gone) return; oops(e); if (!id || e.status === 404) { f.hidden = true; return; } }
  out.filter((m) => m.room === id).forEach(mine); bottom(); if (!f.hidden) box.focus(); again();
}

// ---------- every conversation, the newest first, whichever side I am on
export async function chats(at) {
  if (!user()) return door(() => chats(at)); const box = h('div', null, h('p.fine', null, t('loading'))); let next = null, soon = 0, gone = false;
  const stop = live.on('message', () => { clearTimeout(soon); soon = setTimeout(() => fill(true), 500); }), stop2 = live.on('refresh', () => fill(true)), lid = h('div.lid');
  open([h('h2', null, t('chatsH')), box, lid], { shut: at.home, left: () => { gone = true; clearTimeout(soon); stop(); stop2(); } });
  const row = (c) => h('li', null, h('button.rowbtn.chat', { type: 'button', onclick: () => talk(at, { id: c.id }, beside(c.with.name, c.listing_title), () => chats(at), { giver: c.role === 'giver' }) },
    h('span.words', null, h('b', null, c.with.name), h('span.fine', null, t('about2', { o: c.listing_title })), c.last_message ? h('span.latest', null, c.last_message) : null), h('span.side-of', null, h('small', null, when(c.last_message_at)), c.unread_count ? h('b.dot', { title: t('unread', { n: c.unread_count }) }, c.unread_count) : null)));
  const list = h('ul.plainlist'), more = h('button.btn.line.wide', { type: 'button', hidden: true, onclick: () => fill() }, t('more'));
  async function fill(anew) {
    try { const page = await get('/conversations', { limit: 20, cursor: anew ? null : next }); if (gone) return; if (anew) list.replaceChildren(); list.append(...page.items.map(row)); next = page.has_more ? page.next_cursor : null; more.hidden = !next; box.replaceChildren(list.children.length ? list : h('p.sub', null, t('noChats')), more); }
    catch (e) { if (!anew) box.append(h('p', null, wrong(e))); }
  }
  await Promise.all([fill(), get('/users/me').then((me) => lid.replaceChildren(...switches(me))).catch(() => {})]);
}

/** The chat of a person, and of each shop of their own: open or closed. */
function switches(me) {
  const say = h('p.fine', { role: 'status' });
  const one = (name, on, path) => { const b = h('button.switch', { type: 'button', role: 'switch', 'aria-checked': on, onclick: async () => { const to = b.getAttribute('aria-checked') !== 'true'; b.disabled = true; say.className = 'fine'; say.textContent = ''; try { await put(path, 'PATCH', { chat_open: to }); b.setAttribute('aria-checked', to); word.textContent = t(to ? 'chatOn' : 'chatOff'); say.textContent = t(to ? 'chatOnP' : 'chatOffP'); } catch (e) { say.textContent = wrong(e); say.classList.add('bad'); } b.disabled = false; } }, h('span', null, h('bdi', null, name)), h('i', { 'aria-hidden': 'true' })), word = h('small', null, t(on ? 'chatOn' : 'chatOff')); b.firstChild.append(word); return h('li', null, b); };
  return [h('h3', null, t('chatSwitch')), h('ul', null, one(t('chatMine'), me.chat_open !== false, '/users/me'), (me.providers ?? []).filter((p) => p.name && p.role === 'owner').map((p) => one(p.name, p.chat_open !== false, `/providers/${p.id}`))), say, h('p.fine', null, t('chatSeen'))];
}
