// The live line: one WebSocket for each open page, for hints only (docs/CONTRACT.md, section 28).
// What is written, read and kept goes over the ordinary routes, so nothing is lost without a line; a conversation then asks every few seconds.
//   on(kind, f)   message · read · typing · online · refresh (look again) · line (it came or went). Gives back how to stop.
//   enter(id)     this conversation is being looked at; enter(null): none is
import { API } from './config.js';
import { access, demo, onSession, renewed, user } from './api.js';

const PING = 25e3, PONG = 10e3, UNSEEN = 60e3, WAIT = [1e3, 2e3, 5e3, 1e4, 2e4, 4e4, 6e4], LATER = { 1013: 45e3, 4429: 6e4 };
const ears = new Map(); let line = null, ready = false, room = null, tries = 0, again = 0, beat = 0, silent = 0, unseen = 0, typed = 0, before = false, begun = false;
export const on = (kind, f) => { if (!ears.has(kind)) ears.set(kind, new Set()); ears.get(kind).add(f); return () => ears.get(kind).delete(f); };
const tell = (said) => { for (const f of [...ears.get(said.type) ?? []]) f(said); };
const say = (what) => { if (ready) line.send(JSON.stringify(what)); };

export const at = () => room, up = () => ready;
export const enter = (id) => { if (room === id) return; if (room && !id) say({ type: 'leave' }); room = id; if (id) say({ type: 'open', conversation_id: id }); };
export const typing = () => { if (Date.now() - typed < 2e3) return; typed = Date.now(); say({ type: 'typing' }); };
/** Messages that could not leave yet: kept for as long as the tab lives. */
export const waiting = (list) => { try { if (list) { if (list.length) sessionStorage.setItem('chat.out', JSON.stringify(list)); else sessionStorage.removeItem('chat.out'); return list.length; } const old = JSON.parse(sessionStorage.getItem('chat.out') ?? 'null'); return old?.[0]?.by === user()?.id ? old : null; } catch { return null; } };

function dial() {
  clearTimeout(again); again = 0; if (line || !user() || document.visibilityState === 'hidden') return;
  const own = line = new WebSocket(new URL(`${API}/live`, location.href).href.replace(/^http/, 'ws')); let since = 0;
  own.onopen = () => own.send(JSON.stringify({ type: 'hello', token: access() }));
  own.onmessage = ({ data }) => {
    if (own !== line) return; clearTimeout(silent); silent = 0; const said = JSON.parse(data);
    if (said.type !== 'ready') { if (said.type === 'refresh' && room) say({ type: 'open', conversation_id: room }); return tell(said); }
    ready = true; since = Date.now(); if (room) say({ type: 'open', conversation_id: room }); tell({ type: 'line', up: true }); if (before) tell({ type: 'refresh' }); before = true;
    beat = setInterval(() => { say({ type: 'ping' }); silent ||= setTimeout(() => lost(own, 0), PONG); }, PING);
  };
  own.onclose = (e) => lost(own, e.code, since);
}
/** A dead line on a weak net is not always told, so it is also given up when nothing answers. */
async function lost(own, code, since = 0) {
  if (own !== line) return; line = null; const was = ready; ready = false; clearInterval(beat); clearTimeout(silent); silent = 0; own.onclose = null; own.close(); if (was) tell({ type: 'line', up: false });
  if (since && Date.now() - since > 2e4) tries = 0;
  if (code === 4401 && !(tries++ < 3 && await renewed())) return;
  // Not everybody in the same second when the server starts anew.
  const wait = LATER[code] ?? WAIT[Math.min(tries++, WAIT.length - 1)]; if (!line) { clearTimeout(again); again = setTimeout(dial, wait * (.5 + Math.random())); }
}
const hang = () => { clearTimeout(again); const own = line; if (own) { line = null; ready = false; clearInterval(beat); clearTimeout(silent); silent = 0; own.onclose = null; own.close(1000); tell({ type: 'line', up: false }); } };

export function start() {
  if (begun) return; begun = true;
  if (demo) { addEventListener('sample', (e) => tell(e.detail)); ready = false; return; }
  let who = user()?.id; dial();
  onSession((u) => { if (u?.id === who) return; who = u?.id; before = false; tries = 0; hang(); dial(); });
  addEventListener('online', () => { tries = 0; dial(); }); addEventListener('pagehide', hang); addEventListener('pageshow', (e) => { if (e.persisted) dial(); });
  document.addEventListener('visibilitychange', () => { clearTimeout(unseen); if (document.visibilityState === 'hidden') unseen = setTimeout(hang, UNSEEN); else { tries = 0; if (line) { if (ready) { say({ type: 'ping' }); silent ||= setTimeout(() => lost(line, 0), PONG); } } else dial(); } });
}
