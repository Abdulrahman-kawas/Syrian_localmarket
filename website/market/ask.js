// "Ask Lamma": a sentence in somebody's own words becomes filters of the list, or one of the answers in help.js (docs/CONTRACT.md section 30).
// Nothing a machine has written is ever shown here. Without a key on the server the field is locked, and the answers below it are there all the same.
import { get, post, user, demo } from './api.js';
import { h, t, lang, wrong } from './ui.js';
import { HELP, PARTS } from './help.js';
import { open, door, found } from './page.js';

let typed = '';  // survives signing in
const words = (name) => { const [, go, qa, aa, qe, ae] = HELP[name], ar = lang === 'ar'; return { go, q: ar ? qa : qe, a: (ar ? aa : ae).split(/\[(\w+)\]/).map((x, i) => i % 2 ? h('b', null, t(x)) : x) }; };
const body = (name) => { const { go, a } = words(name); return [h('p', null, a), go ? h('p', null, h('a.go-link', { href: go[0] }, t(go[1]))) : null]; };
/** One question that opens on a press. */
const question = (name) => h('details.qa', { id: `help-${name}` }, h('summary', null, words(name).q), body(name));

/** name: the question that stands open already (offers.html#help=pay). */
export async function page(at, name) {
  const config = demo ? null : at.S.config ?? await get('/config').catch(() => null), on = config?.features?.ai === true; if (!location.hash.startsWith('#help')) return;
  const field = h('input', { name: 'ask', maxLength: 200, autocomplete: 'off', enterKeyHint: 'send', placeholder: t('askEg'), disabled: !on, value: typed, oninput: () => { typed = field.value; } });
  const button = h('button.btn', { type: 'submit', disabled: !on }, t(on && !user() ? 'askIn' : 'askGo'), on ? null : h('span.mark', null, t('soonTag'))), say = h('p.fine', { role: 'status' }), answer = h('div.answer', { role: 'status' });
  const form = h('form.ask', { onsubmit: (e) => { e.preventDefault(); ask(); } }, h('label', null, h('span', null, t('askL')), field), button);
  let busy = false;  // not disabled meanwhile: a disabled button loses the place of whoever uses the keyboard
  async function ask() {
    const text = field.value.trim(); if (busy) return; if (!user()) return door(() => { history.replaceState(null, '', '#help'); page(at); }); if (text.length < 2) return field.focus();
    answer.replaceChildren(); say.className = 'fine'; say.textContent = t('askBusy'); busy = true; form.ariaBusy = 'true';
    try {
      const { search, topics } = await post('/ask', { text }), known = topics.filter((x) => HELP[x]); say.textContent = ''; if (!field.isConnected) return;
      if (search && !known.length) { typed = ''; return await found(search); }
      if (!known.length) { say.textContent = t('askNone'); return; }
      answer.append(h('h3', null, t('askDid')), ...known.map((x, i) => i ? question(x) : h('section.qa', null, h('h4', null, words(x).q), body(x))), ...(search ? [h('button.btn.line', { type: 'button', onclick: () => found(search) }, t('askSee'))] : []));
    } catch (e) { say.textContent = e.code === 'RATE_LIMITED' ? t('askMany') : wrong(e); say.classList.add('bad'); }
    finally { busy = false; form.ariaBusy = 'false'; }
  }
  open([h('h2', null, t('askH')), form, h('p.fine', null, t(on ? 'askP' : 'askSoon')), say, answer, h('h3', null, t('askAll')), ...PARTS.map((p) => h('section.qas', null, h('h4', null, t(`askPart.${p}`)), Object.keys(HELP).filter((x) => HELP[x][0] === p).map(question)))], { name: 'help', shut: at.home });
  const it = HELP[name] && document.getElementById(`help-${name}`); if (it) { it.open = true; it.scrollIntoView({ block: 'center' }); it.firstChild.focus({ preventScroll: true }); } else if (on && user() && typed) field.focus();
}
