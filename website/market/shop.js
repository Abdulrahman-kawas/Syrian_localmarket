// Putting a shop on the map: the pin stands still, the map moves under it, the streets under it become buttons.
import { get, post, user, demo } from './api.js';
import { t, h, addressLine } from './ui.js';
import { wrong } from './page.js';
import { CODES } from './words.js';

const box = document.querySelector('#add'); let street = null, leave = null;
box.addEventListener('close', () => { street?.remove(); street = null; const f = leave; leave = null; f?.(); });

export async function addShop({ S, sight, centre, home, door, done }) {
  if (!user()) return door(() => { location.hash = 'add'; addShop({ S, sight, centre, home, door, done }); });
  leave = home; let at = S.street ? S.street.map.getCenter() : S.me ?? centre(), near = [], sure = false, wait = 0, turn = 0;
  const field = (name, label, props = {}) => h('label', null, h('span', null, label, props.required ? '' : h('small', null, ` ${t('optional')}`)), h('input', { name, maxLength: 80, autocomplete: 'off', ...props }));
  const map = h('div.street'), say = h('p.fine', { role: 'status' }), streets = h('div.chips', { role: 'group', 'aria-label': t('under') }), hint = h('p.fine', null, t('tooFar')), found = h('ul.found', { hidden: true });
  const find = h('input', { type: 'search', placeholder: t('find'), 'aria-label': t('find'), autocomplete: 'off' }), put = h('button.btn.wide', { type: 'submit' }, t('put'));
  const form = h('form.fields', { onsubmit: save }, h('h3', null, t('under')), streets, hint, field('street', t('street')), h('div.two', null, field('building', t('building'), { maxLength: 40 }), field('floor', t('floor'), { maxLength: 20 })), field('landmark', t('landmark'), { placeholder: t('landmarkEg'), maxLength: 120 }), field('quarter', t('quarter'), { maxLength: 60 }), h('hr'), field('name', t('shopName'), { required: true, minLength: 2 }), h('label', null, t('shopKind'), h('select', { name: 'kind', required: true }, Object.entries(t('shopKinds')).map(([k, v]) => h('option', { value: k }, v)))), field('phone', t('shopPhone'), { type: 'tel', dir: 'ltr', maxLength: 20 }), say, put);
  box.replaceChildren(h('button.x', { type: 'button', 'aria-label': t('close'), onclick: () => box.close() }, '×'), h('div.placing', null, map, h('i.pinhere', { 'aria-hidden': 'true' }), h('div.finder', null, find, found), h('button.tool.strong.here', { type: 'button', onclick: here }, t('whereI'))), h('div.in', null, h('h2', { id: 'addTitle' }, t('addH')), h('p.sub', null, t('addP')), form));
  box.setAttribute('aria-labelledby', 'addTitle'); if (!box.open) box.showModal();
  const { streetMap } = await import('./map.js');
  try { street = await streetMap(map, { tiles: S.config?.map?.tilejson_url, note: S.config?.map?.attribution, look: sight(), center: at, zoom: S.street ? Math.max(16.6, S.street.map.getZoom()) : 16.6, on: { move: (_, zoom, c) => { at = { lat: c.lat, lng: c.lng }; look(zoom); }, slow: () => { say.textContent = t('mapFail'); } } }); } catch { say.textContent = t('mapFail'); }
  if (!box.open) { street?.remove(); street = null; return; }

  function look(zoom) {
    hint.hidden = zoom >= 16; clearTimeout(wait); map.parentElement.classList.add('moving');
    wait = setTimeout(async () => {
      map.parentElement.classList.remove('moving'); const mine = ++turn, here = await get('/geo/address', { lat: at.lat.toFixed(6), lng: at.lng.toFixed(6) }).catch(() => null); if (mine !== turn || !street) return;
      near = here?.near ?? []; sure = false; const own = street.streetsAt(at), list = here?.streets?.length && !(demo && own.length) ? here.streets : own, ar = document.documentElement.lang === 'ar', input = form.elements.street;
      streets.replaceChildren(...list.map((s) => { const n = ar ? s.name_ar : s.name_en ?? s.name_ar; return h('button', { type: 'button', 'aria-pressed': input.value === s.name_ar, onclick: (e) => { input.value = s.name_ar; for (const b of streets.children) b.setAttribute('aria-pressed', b === e.currentTarget); } }, n, h('small', null, ` ${t('m', { n: s.distance_m })}`)); }));
      if (!list.length && zoom >= 16) streets.replaceChildren(h('p.fine', null, t('nostreet'))); if (here?.quarter && !form.elements.quarter.value) form.elements.quarter.value = here.quarter;
    }, 300);
  }
  let typed = 0; find.addEventListener('input', () => { clearTimeout(typed); typed = setTimeout(async () => {
    const q = find.value.trim(), list = q.length > 1 ? await get('/geo/search', { q, lat: at.lat, lng: at.lng, limit: 6 }).catch(() => []) : []; found.hidden = !list.length;
    found.replaceChildren(...list.map((r) => h('li', null, h('button', { type: 'button', onclick: () => { found.hidden = true; find.value = r.name_ar; street?.go({ center: [r.lng, r.lat], zoom: r.type === 'place' ? 14.5 : 17.5 }); } }, h('b', null, (document.documentElement.lang === 'ar' ? r.name_ar : r.name_en) ?? r.name_ar), h('small', null, r.governorate ? ` ${GOVS[CODES.indexOf(r.governorate)]?.[document.documentElement.lang === 'ar' ? 1 : 2] ?? ''}` : '')))));
  }, 250); });
  function here() { navigator.geolocation?.getCurrentPosition(({ coords: c }) => { street?.go({ center: [c.longitude, c.latitude], zoom: 18 }); say.textContent = t('exact', { n: Math.round(c.accuracy) }); }, () => { say.textContent = t('noPlace'); }, { enableHighAccuracy: true, timeout: 12000 }); }
  async function save(e) {
    e?.preventDefault(); const f = form.elements, part = (n) => f[n].value.trim() || null, address = { quarter: part('quarter'), street: part('street'), building: part('building'), floor: part('floor'), landmark: part('landmark') }, name = f.name.value.trim(); say.classList.remove('bad');
    if (!address.street && !address.landmark) { say.textContent = t('needOne'); say.classList.add('bad'); f.street.focus(); return; }
    const like = near.find((s) => s.name && (s.name.includes(name) || name.includes(s.name)));
    if (like && !sure) { say.replaceChildren(t('yours', { n: like.name }), ' ', h('button.link', { type: 'button', onclick: () => { say.textContent = t('claimIt'); } }, t('isMine')), ' ', h('button.link', { type: 'button', onclick: () => { sure = true; save(); } }, t('notMine'))); return; }
    put.disabled = true;
    try { const p = await post('/providers', { name, kind: f.kind.value, lat: at.lat, lng: at.lng, address, ...(part('phone') ? { phone: part('phone') } : {}) }); const spot = { lat: at.lat, lng: at.lng }; box.querySelector('.in').replaceChildren(h('h2', null, t('putH', { n: name })), h('p.sub', null, addressLine(address)), h('p', null, t('putP')), h('button.btn.wide', { type: 'button', onclick: () => { leave = null; box.close(); done({ ...p, ...spot }); } }, t('seeIt'))); map.parentElement.classList.add('landed'); }
    catch (x) { put.disabled = false; say.textContent = wrong(x); say.classList.add('bad'); }
  }
}
