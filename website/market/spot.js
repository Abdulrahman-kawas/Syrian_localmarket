// A point on the map that somebody puts there, and the streets under it, which become buttons.
import { get, demo } from './api.js';
import { h, t, lang } from './ui.js';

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
