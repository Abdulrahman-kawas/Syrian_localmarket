// Signing in, and signing up the first time: a dialog on the offers page, a page of its own in account.html.
//   show(nodes)     puts the step on the screen and gives back its box
//   done(user)      somebody is in
//   config()        what the server says about its ways in
//   fresh           the first time: name and governorate are asked beside the e-mail
//   go              what the button in the e-mail brought along: ticket()
import { post, put, signIn, onSession, Refused } from './api.js';
import { CODES } from './words.js';
import { API, SAMPLE_CODE } from './config.js';
import { $, $$, h, t, lang, dark, mine, wrong } from './ui.js';

const digits = (s) => s.replace(/[٠-٩]/g, (d) => d.charCodeAt(0) - 1632).replace(/\D/g, '');
export const codeField = () => h('label', null, t('code'), h('input.code', { name: 'c', inputMode: 'numeric', autocomplete: 'one-time-code', required: true, maxLength: 8, dir: 'ltr' }));
export const typedCode = (f) => digits(f.elements.c.value);
/** The trial has no post office: it shows the code. With go = false it is only filled in, and the person presses the button themselves. */
export const shownCode = (dev, f, go = true) => dev ? h('p.dev', null, t('shown', { code: dev }), ' ', h('button.link', { type: 'button', onclick: () => { f().elements.c.value = dev; if (go) f().requestSubmit(); } }, t(go ? 'inNow' : 'fill'))) : null;
/** Runs a job with the buttons of a form off, and says what went wrong. */
export async function busy(e, form, say, job, except) {
  e?.preventDefault(); say.classList.remove('bad'); say.textContent = ''; const b = $$('button', form).filter((x) => !x.disabled); b.forEach((x) => { x.disabled = true; });
  try { return await job(); } catch (x) { if (!(x instanceof Refused)) throw x; if (x.code === except) return x; say.textContent = wrong(x); say.classList.add('bad'); return null; } finally { b.forEach((x) => { x.disabled = false; }); }
}
export const nameFields = (d = {}) => [h('label', null, t('first'), h('input', { name: 'a', required: true, maxLength: 40, autocomplete: 'given-name', value: d.first_name ?? '' })), h('label', null, t('last'), h('input', { name: 'b', required: true, maxLength: 40, autocomplete: 'family-name', value: d.last_name ?? '' }))];
export const placeField = (code) => { const s = h('select', { name: 'g', autocomplete: 'off' }, h('option', { value: '' }, t('pickPlace')), CODES.map((c, i) => h('option', { value: c }, mine(GOVS[i])))); s.value = code ?? ''; return h('label', null, t('yourPlace'), s); };
const names = (f) => ({ first_name: f.elements.a.value.trim(), last_name: f.elements.b.value.trim() });

let gsi = null, started = false, hand = null, tick = 0;
const googleScript = () => gsi ??= new Promise((ok, no) => document.head.append(h('script', { src: 'https://accounts.google.com/gsi/client', async: true, onload: ok, onerror: () => { gsi = null; no(); } })));
const googleReady = (id, then) => { hand = then; if (!started) { started = true; globalThis.google.accounts.id.initialize({ client_id: id, callback: (r) => hand(r), ux_mode: 'popup' }); } };

// What this browser remembers: the address that got in last, and the one that was just sent an e-mail. The button in that e-mail then needs no second press here.
const MAIL = 'mail.last', ASKED = 'mail.asked', HOLD = 6e5, stash = (k, v) => { try { if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, JSON.stringify(v)); } catch { /* private mode */ } }, stashed = (k) => { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } };
export const forget = () => { stash(MAIL, null); stash(ASKED, null); };
/** The button in the e-mail leads to account.html#go=…: the code and the address it was sent to. Taken out of the address bar at once. */
export function ticket() {
  const k = location.hash.match(/^#go=([\w-]+)$/)?.[1]; if (!k) return null; history.replaceState(null, '', location.pathname);
  try { const m = new TextDecoder().decode(Uint8Array.from(atob(k.replace(/-/g, '+').replace(/_/g, '/')), (c) => c.charCodeAt(0))).match(/^(\d{6})(\S+@\S+)$/); return m && { code: m[1], email: m[2] }; } catch { return null; }
}
const ENVELOPE = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="3"/><path d="m4 7.500 8 6 8-6"/></svg>';

export function signing({ show, done, config, fresh = false, go = null }) {
  let email = '', google = null, resend = 0, about = null, own = false, off = null; const say = h('p.fine', { role: 'status' }), L = lang;
  const step = (kids) => { clearInterval(tick); off?.(); off = null; return show(kids); };
  // The governorate is a wish, not a condition: nobody stays outside because of it.
  const enter = async (u) => { clearInterval(tick); off?.(); off = null; if (email) stash(MAIL, email); stash(ASKED, null); if (about?.g && !u.governorate) await put('/users/me', 'PATCH', { governorate: about.g }).catch(() => {}); done(u); };
  function askNames(d, again) {
    const f = h('form.fields', { onsubmit: (e) => busy(e, f, say, async () => enter(await again(names(f)))) }, nameFields(d), h('button.btn.wide', { type: 'submit' }, t('go')));
    step([h('h2', null, t('nameH')), h('p.sub', null, t('nameP')), f, say]); f.elements.a.focus();
  }
  /** The code proves the address, typed or brought along by the button in the e-mail. */
  async function prove(e, form, digits) {
    const body = async (n = {}) => { own = true; try { return await signIn('/auth/email/verify', { email, code: digits(), locale: L, ...(google ? { credential: google } : {}), ...about?.names, ...n }); } finally { own = false; } };
    const need = await busy(e, form, say, async () => { await enter(await body()); return null; }, 'NAME_NEEDED'); if (need) askNames(need.details, body);
  }
  function code({ dev_code: dev, button }) {
    const again = h('button.link', { type: 'button', onclick: () => busy(null, f, say, start) }), f = h('form.fields', { onsubmit: (e) => prove(e, f, () => typedCode(f)) }, codeField(), shownCode(dev, () => f), h('button.btn.wide', { type: 'submit' }, t('confirm')));
    step([h('h2', null, t('codeH')), h('p.sub', null, t(button ? 'codeB' : 'codeP', { email })), f, say, h('p.row', null, again, h('button.link', { type: 'button', onclick: () => byMail() }, t('change')))]); f.elements.c.focus();
    const count = () => { const left = Math.ceil((resend - Date.now()) / 1000); again.disabled = left > 0; again.textContent = left > 0 ? t('againIn', { n: left }) : t('again'); }; count(); tick = setInterval(count, 1000);
    f.elements.c.addEventListener('input', () => { if (typedCode(f).length === 6) f.requestSubmit(); });
    off = onSession((u) => { if (u && !own) enter(u); });  // the button in the e-mail was pressed, in another tab
  }
  const start = async () => { const r = await post('/auth/email/start', { email, locale: L }); resend = Date.now() + r.resend_after * 1000; stash(ASKED, { email, about, at: Date.now() }); code(r); };
  /** From the button in the e-mail. Where it was asked for, that is all. Anywhere else one press more: nobody gets into an account by only opening a link, and programs that look through e-mails do not use up the code. */
  function arrived({ email: to, code: digits }) {
    email = to; const asked = stashed(ASKED), here = asked?.email === to && Date.now() - asked.at < HOLD; if (here) about = asked.about;
    const b = h('button.btn.wide', { type: 'submit' }, t('inNow')), f = h('form.fields', { onsubmit: (e) => prove(e, f, () => digits) }, b);
    step([h('h2', null, t('goH')), h('p.sub', null, t('goP', { email })), f, say, h('p.fine', null, t('goNot')), h('p.row', null, h('button.link', { type: 'button', onclick: () => byMail() }, t('again')))]); if (here) f.requestSubmit(); else b.focus({ preventScroll: true });
  }
  async function withGoogle({ credential }) {
    google = credential; const body = (n = {}) => signIn('/auth/google', { credential, locale: L, ...n });
    try { await enter(await body()); } catch (e) { if (e.code === 'NAME_NEEDED') return askNames(e.details, body); byMail(e.details?.email); say.textContent = wrong(e); say.classList.add('bad'); if (e.details?.reason !== 'use_email') google = null; }
  }
  function byMail(fill = '') {
    const f = h('form.fields', { onsubmit: (e) => { email = f.elements.e.value.trim(); about = fresh ? { names: names(f), g: f.elements.g.value } : null; busy(e, f, say, start); } },
      fresh ? [h('div.pairs', null, nameFields(about?.names))] : null, h('label', null, t('mail'), h('input', { name: 'e', type: 'email', required: true, autocomplete: 'email', inputMode: 'email', dir: 'ltr', value: fill || email, placeholder: 'name@example.com' })), fresh ? placeField(about?.g) : null, h('button.btn.wide', { type: 'submit' }, t('send')));
    step([h('h2', null, t(fresh ? 'newH' : 'inH')), h('p.sub', null, t(fresh ? 'newP' : 'inP')), trial(), f, say, h('p.row', null, h('button.link', { type: 'button', onclick: () => first() }, t('back')))]); f.elements[fresh ? 'a' : 'e'].focus({ preventScroll: true });
  }
  const trial = () => API ? null : h('p.dev', null, t('trialIn'), ' ', h('b', { dir: 'ltr' }, SAMPLE_CODE));
  /** The ways in, one button each. An address that got in from this browser before needs no typing. */
  function first() {
    const ways = config()?.sign_in, id = ways?.google_client_id, last = fresh ? null : stashed(MAIL), slot = h('div.gsi');
    const mail = h('button.way', { type: 'button', onclick: () => { if (!last) return byMail(); email = last; about = null; busy(null, box, say, start); } }, h('i', { 'aria-hidden': 'true' }), h('span', null, t('mailGo'), last ? h('small', { dir: 'ltr' }, last) : null)); mail.firstChild.innerHTML = ENVELOPE;
    const box = h('div.ways-in', null, id ? slot : h('button.way', { type: 'button', disabled: true }, h('span', null, t('googleGo')), h('small', null, t('soonTag'))), ways?.email === false ? null : mail, last ? h('button.link', { type: 'button', onclick: () => byMail() }, t('mailOther')) : null);
    step([h('h2', null, t(fresh ? 'newH' : 'inH')), h('p.sub', null, t(fresh ? 'newP' : 'inP')), trial(), box, say]); if (!id) return;
    googleScript().then(() => { googleReady(id, withGoogle); globalThis.google.accounts.id.renderButton(slot, { theme: dark() ? 'filled_black' : 'outline', size: 'large', shape: 'pill', text: 'continue_with', locale: L, width: Math.min(360, slot.clientWidth || 300) }); }).catch(() => slot.remove());
  }
  if (go) arrived(go); else first();
}
