// Signing in, and signing up the first time: a dialog on the offers page, a page of its own in account.html.
//   show(nodes)     puts the step on the screen and gives back its box
//   done(user)      somebody is in
//   config()        what the server says about its ways in
//   fresh           the first time: name and governorate are asked beside the e-mail
import { post, put, signIn, Refused } from './api.js';
import { CODES } from './words.js';
import { API, SAMPLE_CODE } from './config.js';
import { $, $$, h, t, lang, dark, mine, wrong } from './ui.js';

const digits = (s) => s.replace(/[٠-٩]/g, (d) => d.charCodeAt(0) - 1632).replace(/\D/g, '');
export const codeField = () => h('label', null, t('code'), h('input.code', { name: 'c', inputMode: 'numeric', autocomplete: 'one-time-code', required: true, maxLength: 8, dir: 'ltr' }));
export const typedCode = (f) => digits(f.elements.c.value);
/** The trial has no post office: it shows the code. With go = false it is only filled in, and the person presses the button themselves. */
export const shownCode = (dev, f, go = true) => dev ? h('p.dev', null, t('shown', { code: dev }), ' ', h('button.link', { type: 'button', onclick: () => { f().elements.c.value = dev; if (go) f().requestSubmit(); } }, t('fill'))) : null;
/** Runs a job with the buttons of a form off, and says what went wrong. */
export async function busy(e, form, say, job, except) {
  e?.preventDefault(); say.classList.remove('bad'); say.textContent = ''; const b = $$('button', form); b.forEach((x) => { x.disabled = true; });
  try { return await job(); } catch (x) { if (!(x instanceof Refused)) throw x; if (x.code === except) return x; say.textContent = wrong(x); say.classList.add('bad'); return null; } finally { b.forEach((x) => { x.disabled = false; }); }
}
export const nameFields = (d = {}) => [h('label', null, t('first'), h('input', { name: 'a', required: true, maxLength: 40, autocomplete: 'given-name', value: d.first_name ?? '' })), h('label', null, t('last'), h('input', { name: 'b', required: true, maxLength: 40, autocomplete: 'family-name', value: d.last_name ?? '' }))];
export const placeField = (code) => { const s = h('select', { name: 'g', autocomplete: 'off' }, h('option', { value: '' }, t('pickPlace')), CODES.map((c, i) => h('option', { value: c }, mine(GOVS[i])))); s.value = code ?? ''; return h('label', null, t('yourPlace'), s); };
const names = (f) => ({ first_name: f.elements.a.value.trim(), last_name: f.elements.b.value.trim() });

let gsi = null, started = false, hand = null, tick = 0;
const googleScript = () => gsi ??= new Promise((ok, no) => document.head.append(h('script', { src: 'https://accounts.google.com/gsi/client', async: true, onload: ok, onerror: () => { gsi = null; no(); } })));
const googleReady = (id, then) => { hand = then; if (!started) { started = true; globalThis.google.accounts.id.initialize({ client_id: id, callback: (r) => hand(r), ux_mode: 'popup' }); } };

export function signing({ show, done, config, fresh = false }) {
  let email = '', google = null, resend = 0, about = null; const say = h('p.fine', { role: 'status' }), L = lang;
  const step = (kids) => { clearInterval(tick); return show(kids); };
  // The governorate is a wish, not a condition: nobody stays outside because of it.
  const enter = async (u) => { clearInterval(tick); if (about?.g && !u.governorate) await put('/users/me', 'PATCH', { governorate: about.g }).catch(() => {}); done(u); };
  function askNames(d, again) {
    const f = h('form.fields', { onsubmit: (e) => busy(e, f, say, async () => enter(await again(names(f)))) }, nameFields(d), h('button.btn.wide', { type: 'submit' }, t('go')));
    step([h('h2', null, t('nameH')), h('p.sub', null, t('nameP')), f, say]); f.elements.a.focus();
  }
  function code(dev) {
    const again = h('button.link', { type: 'button', onclick: () => busy(null, f, say, start) }), f = h('form.fields', { onsubmit: async (e) => {
      const body = (n = {}) => signIn('/auth/email/verify', { email, code: typedCode(f), locale: L, ...(google ? { credential: google } : {}), ...about?.names, ...n });
      const need = await busy(e, f, say, async () => { await enter(await body()); return null; }, 'NAME_NEEDED'); if (need) askNames(need.details, body);
    } }, codeField(), shownCode(dev, () => f), h('button.btn.wide', { type: 'submit' }, t('confirm')));
    step([h('h2', null, t('codeH')), h('p.sub', null, t('codeP', { email })), f, say, h('p.row', null, again, h('button.link', { type: 'button', onclick: () => first() }, t('change')))]); f.elements.c.focus();
    const count = () => { const left = Math.ceil((resend - Date.now()) / 1000); again.disabled = left > 0; again.textContent = left > 0 ? t('againIn', { n: left }) : t('again'); }; count(); tick = setInterval(count, 1000);
    f.elements.c.addEventListener('input', () => { if (typedCode(f).length === 6) f.requestSubmit(); });
  }
  const start = async () => { const r = await post('/auth/email/start', { email, locale: L }); resend = Date.now() + r.resend_after * 1000; code(r.dev_code); };
  async function withGoogle({ credential }) {
    google = credential; const body = (n = {}) => signIn('/auth/google', { credential, locale: L, ...n });
    try { await enter(await body()); } catch (e) { if (e.code === 'NAME_NEEDED') return askNames(e.details, body); first(e.details?.email); say.textContent = wrong(e); say.classList.add('bad'); if (e.details?.reason !== 'use_email') google = null; }
  }
  async function first(fill = '') {
    const id = config()?.sign_in?.google_client_id, slot = h('div.gsi'), f = h('form.fields', { onsubmit: (e) => { email = f.elements.e.value.trim(); about = fresh ? { names: names(f), g: f.elements.g.value } : null; busy(e, f, say, start); } },
      fresh ? [h('div.pairs', null, nameFields(about?.names))] : null, h('label', null, t('mail'), h('input', { name: 'e', type: 'email', required: true, autocomplete: 'email', inputMode: 'email', dir: 'ltr', value: fill || email, placeholder: 'name@example.com' })), fresh ? placeField(about?.g) : null, h('button.btn.wide', { type: 'submit' }, t('send')));
    step([h('h2', null, t(fresh ? 'newH' : 'inH')), h('p.sub', null, t(fresh ? 'newP' : 'inP')), API ? null : h('p.dev', null, t('trialIn'), ' ', h('b', { dir: 'ltr' }, SAMPLE_CODE)), id ? slot : null, id ? h('p.or', null, t('or')) : null, f, say]);
    if (!id) return f.elements[fresh ? 'a' : 'e'].focus({ preventScroll: true });
    googleScript().then(() => { googleReady(id, withGoogle); globalThis.google.accounts.id.renderButton(slot, { theme: dark() ? 'filled_black' : 'outline', size: 'large', shape: 'pill', text: 'continue_with', locale: L, width: Math.min(360, slot.clientWidth || 300) }); }).catch(() => { slot.nextElementSibling?.remove(); slot.remove(); });
  }
  first();
}
