// A point on the map that somebody puts there, and the streets under it, which become buttons.
import { get, demo } from './api.js';
import { h, t, lang } from './ui.js';
import { CODES } from './words.js';

/** What the server and the map know about this point. `near`: shops that are there already. */
export async function around(at, street) {
  const here = await get('/geo/address', { lat: at.lat.toFixed(6), lng: at.lng.toFixed(6) }).catch(() => null), own = street?.streetsAt(at) ?? [];
  return { near: here?.near ?? [], quarter: here?.quarter ?? null, place: here?.place ?? null, governorate: here?.governorate ?? null, streets: here?.streets?.length && !(demo && own.length) ? here.streets : own };
}
/** One button for each street; pressing it writes its name into the field. */
export const streetButtons = (streets, input, wrote = () => {}) => streets.map((s) => {
  const name = lang === 'ar' ? s.name_ar : s.name_en ?? s.name_ar;
  return h('button', { type: 'button', 'aria-pressed': input.value === s.name_ar, onclick: (e) => { const b = e.currentTarget; input.value = s.name_ar; for (const x of b.parentElement.children) x.setAttribute('aria-pressed', x === b); wrote(); } }, name, h('small', null, ` ${t('m', { n: s.distance_m })}`));
});
/** A field over the map for a quarter, a street or a shop. `at()`: where the map is now; `go(to)`: take it there. */
export function finder(at, go) {
  const find = h('input', { type: 'search', placeholder: t('find'), 'aria-label': t('find'), autocomplete: 'off' }), found = h('ul.found', { hidden: true }); let typed = 0;
  find.addEventListener('input', () => { clearTimeout(typed); typed = setTimeout(async () => {
    const q = find.value.trim(), near = at(), list = q.length > 1 ? await get('/geo/search', { q, lat: near?.lat, lng: near?.lng, limit: 6 }).catch(() => []) : []; found.hidden = !list.length;
    found.replaceChildren(...list.map((r) => { const g = GOVS[CODES.indexOf(r.governorate)]; return h('li', null, h('button', { type: 'button', onclick: () => { found.hidden = true; find.value = r.name_ar; go({ center: [r.lng, r.lat], zoom: r.type === 'place' ? 14.5 : 17.5 }); } }, h('b', null, (lang === 'ar' ? r.name_ar : r.name_en) ?? r.name_ar), h('small', null, g ? ` ${g[lang === 'ar' ? 1 : 2]}` : ''))); }));
  }, 250); });
  return h('div.finder', null, find, found);
}
