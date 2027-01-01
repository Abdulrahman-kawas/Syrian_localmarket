// What both pages share: the language, small helpers, dates, money, and the card of an offer.
import { WORDS, CODES } from './words.js';
import { per } from './units.js';

export const $ = (s, at = document) => at.querySelector(s), $$ = (s, at = document) => [...at.querySelectorAll(s)], root = document.documentElement;
export const keep = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch { return null; } };
export const dark = () => isNight();  // react.js
export let lang = keep('lang') === 'en' ? 'en' : 'ar';
export const setLang = (l) => { lang = l; keep('lang', l); };
export const mine = (g) => g[lang === 'ar' ? 1 : 2];  // the name of a row of GOVS
export const t = (k, o = {}) => { const v = k.split('.').reduce((a, b) => a?.[b], WORDS[lang]); return typeof v === 'string' ? v.replace(/\{(\w+)\}/g, (_, x) => o[x] ?? '') : v; };
/** h('p.fine', {onclick}, 'text', child, …): text is always set as text, never as HTML. */
export function h(tag, props, ...kids) {
  const [name, ...cls] = tag.split('.'), e = document.createElement(name); if (cls.length) e.className = cls.join(' ');
  for (const [k, v] of Object.entries(props ?? {})) { if (v === undefined || v === null || (v === false && !k.startsWith('aria-'))) continue; if (k.startsWith('aria-')) e.setAttribute(k, String(v)); else if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k in e && k !== 'list' && k !== 'form') e[k] = v; else e.setAttribute(k, v === true ? '' : v); }
  e.append(...kids.flat().filter((k) => k !== null && k !== undefined && k !== false)); return e;
}
export const many = (n) => t(`offers.${n === 1 ? 'one' : n === 2 ? 'two' : lang === 'ar' && n % 100 >= 3 && n % 100 <= 10 ? 'few' : 'many'}`, { n: n.toLocaleString('en-US') });
export const money = (m) => t('money', { n: Number(m).toLocaleString('en-US') });
export const far = (m) => m === null || m === undefined ? null : m < 950 ? t('m', { n: Math.round(m / 10) * 10 }) : t('km', { n: (m / 1000).toFixed(m < 9500 ? 1 : 0) });

// Dates in Damascus time, wherever the reader is.
const PART = new Intl.DateTimeFormat('en-US', { timeZone: 'Asia/Damascus', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: '2-digit', hourCycle: 'h23' });
const cut = (d) => { const p = Object.fromEntries(PART.formatToParts(d).map((x) => [x.type, x.value])); return { ...p, days: Date.UTC(p.year, p.month - 1, p.day) / 864e5 }; };
/** "today 9:30 pm" */
export function when(iso) {
  const d = cut(new Date(iso)), n = cut(new Date()), H = Number(d.hour), ago = d.days - n.days, clock = `${(H + 11) % 12 + 1}${d.minute === '00' ? '' : `:${d.minute}`} ${t(H < 12 ? 'am' : H < 16 ? 'noon' : 'pm')}`;
  return `${ago === 0 ? t('today') : ago === 1 ? t('tomorrow') : day(`${d.year}-${d.month}-${d.day}`)} ${clock}`;
}
export const isoDay = (n = 0) => new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Damascus' }).format(Date.now() + n * 864e5);
/** "2027-01-11" -> "11 January", and with the year when asked. */
export function day(d, year) {
  const [y, m, x] = d.split('-').map(Number); return new Intl.DateTimeFormat(lang === 'ar' ? 'ar-SY-u-nu-latn' : 'en-GB', { day: 'numeric', month: 'long', ...(year && { year: 'numeric' }), timeZone: 'UTC' }).format(Date.UTC(y, m - 1, x));
}

export const area = (a) => a?.[`name_${lang}`] ?? a?.name_ar ?? '';
/** "Al-Mazzeh, Damascus, Yasmin Street": the quarter, the governorate unless it says so already, and a shop's street. */
const bare = (x) => x.toLowerCase().replace(/^a[a-z]{1,2}-/, '');
export const whereabouts = (o) => { const g = GOVS[CODES.indexOf(o.governorate)], a = area(o.area); return [a, g && !bare(a).includes(bare(mine(g))) ? mine(g) : '', o.street].filter(Boolean).join(t('comma')); };
export const coloured = (e, i) => { const [slug, , , deep, light] = GOVS[i]; for (const [k, v] of [['--g', deep], ['--gl', light], ['--motif', `url(${new URL(`img/motif_${slug}.png`, document.baseURI)})`]]) e.style.setProperty(k, v); return e; };
export const shot = (o) => { const i = o.image ?? o.images?.[0]; return i?.url ?? i?.w640 ?? i?.w240 ?? null; };
/** The giver's own photograph. Without one, a plain tile that says so: no other picture ever stands in for it. */
export const pic = (o, set) => shot(o) ? h('span.pic', null, h('img', { src: shot(o), alt: '', ...set })) : h('span.pic.bare', null, h('small', null, t('noPic')));
export const lessBy = (o) => o.offer_type === 'free' ? null : o.discount_percent ? h('span.less', null, t('lessBy', { n: o.discount_percent })) : null;

/** A small bell, drawn. */
export const bell = () => { const e = document.createElement('i'); e.className = 'bell'; e.setAttribute('aria-hidden', 'true'); e.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 10a6 6 0 0 1 12 0c0 5 2 6 2.500 7H3.500C4 16 6 15 6 10Z"/><path d="M10 20.500h4"/></svg>'; return e; };

/** "Ahmad · A tray of pastry": each part keeps its own direction, whatever the language of the page. */
export const beside = (...parts) => parts.filter(Boolean).map((x) => `\u2068${x}\u2069`).join(' · ');

/** Who sees it signed in gets the price, the shop and the way there. A visitor: what, where about, how much less, until when. */
export function card(o, { i = 0, signed = false, to = '' } = {}) {
  const at = CODES.indexOf(o.governorate), away = signed && far(o.distance_m), giver = o.provider && (o.provider.name ?? t('house'));
  const e = h('a.card', { href: `${to}#offer=${o.id}`, 'data-id': o.id }, pic(o, { width: 480, height: 360, loading: i > 5 ? 'lazy' : 'eager', decoding: 'async' }), o.status === 'reserved' ? h('b.tag.held', null, t('heldTag')) : o.offer_type === 'free' ? h('b.tag', null, t(o.paid_forward ? 'paidTag' : 'free')) : null,
    h('span.txt', null, h('strong', null, o.title), h('span.by', null, giver ? h('span', null, giver) : null, giver && o.provider.verified ? h('i.ok', { title: t('verified') }, '✓') : null, h('span', null, [signed ? whereabouts(o) : at < 0 ? '' : mine(GOVS[at]), away && (o.location_exact ? away : t('about', { d: away }))].filter(Boolean).join(t('comma')))),
      signed ? h('span.cost', null, h('b', null, o.price ? money(o.price) : t('free')), o.price && per(o.unit_label) ? h('small', null, per(o.unit_label)) : null, o.original_price && o.price ? h('s', null, money(o.original_price)) : null, o.price ? lessBy(o) : null) : h('span.cost', null, o.offer_type === 'free' ? h('b', null, t('free')) : lessBy(o)),
      h('span.till', null, o.expiry_date ? t('good', { d: day(o.expiry_date) }) : t('till', { t: when(o.pickup_end) }), o.delivery || o.delivers ? ` · ${t('delivers')}` : '', o.ships ? ` · ${t('ships')}` : '')));
  return h('li', null, at < 0 ? e : coloured(e, at));
}
export const addressLine = (a) => !a ? '' : [a.quarter, a.street, a.building && `${t('building')} ${a.building}`, a.floor && `${t('floor')} ${a.floor}`, a.landmark].filter(Boolean).join(t('comma'));

/** The browser makes the photograph smaller before it is sent. That also takes out the place and time a phone writes into it. */
export async function small(file, side = 1280) {
  const img = await createImageBitmap(file, { imageOrientation: 'from-image' }), k = Math.min(1, side / Math.max(img.width, img.height)), c = document.createElement('canvas');
  c.width = Math.round(img.width * k); c.height = Math.round(img.height * k); const pen = c.getContext('2d'); pen.fillStyle = '#fff'; pen.fillRect(0, 0, c.width, c.height); pen.drawImage(img, 0, 0, c.width, c.height); img.close(); return c.toDataURL('image/jpeg', .82);
}
// What the server refused, in our words.
export const wrong = (e) => { const d = e.details ?? {}; return t(e.code === 'GOOGLE_REFUSED' && d.reason === 'use_email' ? 'errors.use_email' : t(`errors.${e.code}`) ? `errors.${e.code}` : 'errors.other', { ...d, until: d.until ?? d.available_at ? when(d.until ?? d.available_at) : '' }); };
