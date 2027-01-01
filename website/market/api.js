// Talks to the server, keeps the session, renews it. The app's web build on the same address shares the session.
import { API } from './config.js';

const KEY = 'session.v1';
export const demo = !API;
export class Refused extends Error {
  constructor(status, error = {}) { super(error.code ?? 'INTERNAL_ERROR'); this.status = status; this.code = error.code ?? 'INTERNAL_ERROR'; this.details = error.details ?? {}; }
}
export const read = () => { try { return JSON.parse(localStorage.getItem(KEY)); } catch { return null; } };
const listeners = new Set();
export const onSession = (f) => { listeners.add(f); return () => listeners.delete(f); };
const write = (s) => { try { if (s) localStorage.setItem(KEY, JSON.stringify(s)); else localStorage.removeItem(KEY); } catch { /* private mode: this visit only */ } session = s; for (const f of listeners) f(s?.user ?? null); };
let session = read();
export const user = () => session?.user ?? null, access = () => session?.access ?? null;
addEventListener('storage', (e) => { if (e.key === KEY) { session = read(); for (const f of listeners) f(session?.user ?? null); } });
const keepTokens = (t) => write({ access: t.access_token, refresh: t.refresh_token, user: t.user });

async function send(method, path, body, headers, again = false) {
  if (demo) return (await import('./demo.js')).answer(method, path, body, session?.access);
  let r;
  try { r = await fetch(API + path, { method, headers: { ...(body && !(body instanceof FormData) ? { 'Content-Type': 'application/json' } : {}), ...headers }, body: body instanceof FormData ? body : body ? JSON.stringify(body) : undefined }); }
  catch { throw new Refused(0, { code: 'OFFLINE' }); }
  if (r.ok && r.headers.get('Content-Type') === 'application/pdf') return r.blob();
  const text = await r.text(); let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { throw new Refused(r.status, {}); }
  // Many people at once: reading is tried once more, not by everybody in the same second.
  if (r.status === 503 && method === 'GET' && !again) { await new Promise((f) => setTimeout(f, 1000 + Math.random() * 3000)); return send(method, path, body, headers, true); }
  if (!r.ok) throw new Refused(r.status, data?.error);
  return data;
}

// One renewal at a time, also between two open tabs. The other tab may have done it already.
let renewing = null;
/** A new token before the old one is refused, for the live line. False: nobody is signed in any more. */
export const renewed = async () => { try { await renew(); return true; } catch (e) { if (e.status === 401) write(null); return !!session; } };
function renew() {
  const work = async () => {
    const now = read(); if (now && now.access !== session?.access) { session = now; return; }
    if (!session?.refresh) throw new Refused(401, { code: 'UNAUTHORIZED' });
    keepTokens(await send('POST', '/auth/refresh', { refresh_token: session.refresh }));
  };
  return renewing ??= (navigator.locks ? navigator.locks.request(KEY, work) : work()).finally(() => { renewing = null; });
}
export async function call(method, path, body, { once } = {}) {
  const head = () => ({ ...(session?.access ? { Authorization: `Bearer ${session.access}` } : {}), ...(once ? { 'Idempotency-Key': once } : {}) });
  try { return await send(method, path, body, head()); }
  catch (e) {
    if (e.status !== 401 || !session || path.startsWith('/auth/')) throw e;
    try { await renew(); } catch (e2) { if (e2.status === 401) write(null); throw e2; }
    return send(method, path, body, head());
  }
}
export const get = (path, query = {}) => { const q = new URLSearchParams(Object.entries(query).filter(([, v]) => v !== undefined && v !== null && v !== '')); return call('GET', path + (q.size ? `?${q}` : '')); };
export const post = (path, body = {}, o) => call('POST', path, body, o);

export const put = (path, method = 'PUT', body) => call(method, path, body);
/** The photograph, as the browser made it smaller: a data: address. The server answers with the addresses of its own copies. */
export async function upload(photo) {
  if (demo) return { id: crypto.randomUUID(), url: photo };
  return call('POST', '/media', asForm(photo));
}
const asForm = (photo) => { const form = new FormData(); form.append('file', new Blob([Uint8Array.from(atob(photo.split(',')[1]), (c) => c.charCodeAt(0))], { type: 'image/jpeg' }), 'photo.jpg'); return form; };
/** Name, kind and a sentence for an offer, read from its photograph: only a first draft for the giver to correct. */
export const readPicture = (photo, lang) => { const form = asForm(photo); form.append('lang', lang); return call('POST', '/listings/draft', form); };

export async function signIn(path, body) { const t = await send('POST', path, body, {}); keepTokens(t); return t.user; }
/** The account changed: the name in the header follows. */
export const setUser = (u) => { if (session) write({ ...session, user: { ...session.user, ...u } }); };
export async function signOut() { const s = session; write(null); if (s) await send('POST', '/auth/logout', { refresh_token: s.refresh }, {}).catch(() => {}); }
