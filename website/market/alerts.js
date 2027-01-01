// «Tell me»: the shops somebody likes, and how far away they may be (docs/CONTRACT.md, section 29).
import { get, put, user, onSession } from './api.js';
import { h, t, far, wrong, bell } from './ui.js';
import { open, door } from './page.js';
import { finder } from './spot.js';

// What I have chosen: asked for once on a page, and then whatever the server said last.
let known = null; onSession(() => { known = null; });
const chosen = () => known ??= get('/users/me/alerts').catch((e) => { known = null; throw e; });
const now = (a) => { known = Promise.resolve(a); return a; };
const iso = (name) => `\u2068${name}\u2069`;

/** The button beside the name of a shop. What it did is said in `say`. */
export function button(shop, say) {
  let on = false; const label = h('span'), b = h('button.tell', { type: 'button', onclick: press }, bell(), label), n = iso(shop.name);
  const paint = (a) => { on = !!a?.shops.some((s) => s.id === shop.id); label.textContent = t(on ? 'tellOn' : 'tellMe'); b.classList.toggle('on', on); return a; }; paint(); chosen().then(paint).catch(() => {});
  async function press() {
    b.disabled = true; say.classList.remove('bad'); say.textContent = '';
    try {
      paint(await chosen()); const a = paint(now(await put(`/users/me/alerts/shops/${shop.id}`, on ? 'DELETE' : 'PUT'))), mine = a.shops.find((s) => s.id === shop.id);
      say.replaceChildren(!on ? t('tellOff', { n }) : !a.on ? t('tellPaused', { n }) : !mine.within ? t('tellFar', { n, km: a.km }) : t('tellDid', { n }), ' ', h('a.link', { href: '#alerts' }, t('tellSet')));
    } catch (e) { say.textContent = wrong(e); say.classList.add('bad'); } b.disabled = false;
  }
  return b;
}

/** How close the map has to be for a circle of `km` to fill most of a box of `px`. */
const zoomOf = (km, lat, px) => Math.max(5, Math.log2(78271.5 * Math.cos(lat * Math.PI / 180) * px * .84 / (2000 * km)));
const apart = (a, b) => Math.hypot((a.lat - b.lat) * 110574, (a.lng - b.lng) * 111320 * Math.cos(a.lat * Math.PI / 180));

export async function page(at) {
  if (!user()) return door(() => { location.hash = 'alerts'; page(at); });
  let a, street = null, spot = null, over = false, soon = 0; const look = { shut: at.home, name: 'alerts', left: () => { over = true; clearTimeout(soon); street?.remove(); street = null; } }, title = h('h2', null, t('alertsH'));
  open([title, h('p.fine', null, t('loading'))], { shut: at.home }); try { a = await chosen(); } catch (e) { return open([title, h('p', null, wrong(e))], { shut: at.home }); }
  if (location.hash !== '#alerts') return;

  // --- on and off
  const word = h('small'), turn = h('button.switch', { type: 'button', role: 'switch', onclick: () => save({ on: !a.on }, turn) }, h('span', null, t('alertsSwitch'), word), h('i', { 'aria-hidden': 'true' })), say = h('p.fine', { role: 'status' });
  // --- how far, and from where
  const box = h('div.street'), hint = h('p.fine'), here = h('button.tool.strong.here', { type: 'button', onclick: mine }, t('hereI')), hold = h('button.btn.wide', { type: 'button', onclick: () => save({ point: spot, km: km() }, hold) }, t('alertsHere'));
  const range = h('input', { type: 'range', min: 1, max: 40, step: 1, value: a.km, 'aria-label': t('alertsKmL'), oninput: () => { length(); ring(); dots(); }, onchange: () => { near(); if (a.point) { clearTimeout(soon); soon = setTimeout(() => save({ km: km() }), 350); } } }), says = h('output'), km = () => Number(range.value);
  const drop = h('button.link', { type: 'button', onclick: () => save({ point: null }, drop) }, t('alertsDrop')), map = h('div.placing.mini', null, box, h('i.pinhere', { 'aria-hidden': 'true' }), finder(() => spot, ({ center }) => street?.go({ center })), here);
  const any = h('div', null, h('p.sub', null, t('alertsAny')), h('button.btn.line', { type: 'button', onclick: () => { spot ??= at.S.me ?? at.centre(); show(); chart(); } }, t('alertsPut')));
  const reach = h('div', null, map, hint, hold, h('label.reach', null, h('span', null, t('alertsKmL'), says), range), h('p.fine', null, t('alertsPriv')), h('p.row', null, drop));
  // --- the shops
  const many = h('div');

  open([title, h('p.sub', null, t('alertsP')), turn, say, h('div.half', null, h('section', null, h('h3', null, t('alertsWhere')), any, reach), h('section', null, h('h3', null, t('alertsShops')), many)), h('p.fine', null, t('alertsWhen'))], look); spot = a.point; show(); if (spot) chart();

  function length() { says.textContent = t('alertsKm', { n: km() }); range.setAttribute('aria-valuetext', says.textContent); }
  function show() {
    turn.setAttribute('aria-checked', a.on); word.textContent = t(a.on ? 'alertsOn' : 'alertsOff'); any.hidden = !!spot; reach.hidden = !spot; drop.hidden = !a.point; length(); moved(); shops(); dots();
  }
  function away() { return !a.point || apart(a.point, spot) > 120; }  // the server keeps about a hundred metres
  function moved() { if (!spot) return; hold.hidden = !away(); hint.textContent = away() ? t('alertsMove') : ''; hint.hidden = !away(); }
  function shops() {
    if (!a.shops.length) return many.replaceChildren(h('p.sub', null, t('alertsNone')), h('p.row', null, h('button.btn.line', { type: 'button', onclick: (e) => e.target.closest('dialog').close() }, t('alertsLook'))));
    many.replaceChildren(h('ul.plainlist', null, a.shops.map((s) => {
      const wide = Math.max(a.km + 1, Math.ceil((s.distance_m + 50) / 1000)), about = [t(`shopKinds.${s.kind}`), s.distance_m === null ? '' : s.distance_m < 100 ? t('near0') : far(s.distance_m), s.live_offers ? t('alertsNow', { n: s.live_offers }) : t('noOffers')], told = h('span.words', null, h('b', null, s.name), h('span.fine', null, about.filter(Boolean).join(' · ')));
      return h('li.own', null, s.live_offers ? h('a.rowbtn', { href: `#shop=${s.id}` }, told) : h('div.rowbtn', null, told), h('button.link', { type: 'button', onclick: (e) => save(null, e.currentTarget, () => put(`/users/me/alerts/shops/${s.id}`, 'DELETE')) }, t('alertsGone')),
        s.within ? null : h('p.fine.out', null, t('alertsOut', { n: a.km }), wide > 40 ? null : [' · ', h('button.link', { type: 'button', onclick: (e) => { range.value = wide; near(); save({ km: wide }, e.currentTarget); } }, t('alertsWiden', { n: wide }))]));
    })));
  }
  async function save(patch, b, ask = () => put('/users/me/alerts', 'PATCH', patch)) {
    say.className = 'fine'; say.textContent = ''; if (b) b.disabled = true;
    try { a = now(await ask()); if (patch && 'point' in patch) { spot = a.point; if (!spot) { street?.remove(); street = null; } } if (!over) show(); } catch (e) { say.textContent = wrong(e); say.classList.add('bad'); } if (b) b.disabled = false;
  }

  // --- the map: the pin stands still, and the circle goes with it
  async function chart() {
    if (street) return; const from = spot;
    try { const { streetMap } = await import('./map.js'); const made = await streetMap(box, { tiles: at.S.config?.map?.tilejson_url, note: at.S.config?.map?.attribution, look: at.sight(), center: from, zoom: fit(), names: 7, on: { move: (_, zoom, c) => { if (!street) return; spot = { lat: c.lat, lng: c.lng }; moved(); } } }); if (over || !spot) return made.remove(); street = made; street.map.on('move', ring); ring(); dots(); }
    catch { hint.hidden = false; hint.textContent = t('mapFail'); }
  }
  function fit() { return zoomOf(km(), spot.lat, Math.min(box.clientWidth, box.clientHeight) || 220); }
  function near() { const c = street?.map.getCenter(); if (c) street.go({ center: [c.lng, c.lat], zoom: fit() }); }
  function ring() { const c = street?.map.getCenter(); if (c) street.reach(c, km()); }
  function dots() { street?.pins(a.shops.map((s) => ({ lat: s.lat, lng: s.lng, name: s.name, order: 1, image: `dot|||${s.distance_m === null || s.distance_m <= km() * 1000 ? 1 : ''}` }))); }
  function mine() {
    navigator.geolocation?.getCurrentPosition(({ coords: c }) => { spot = { lat: c.latitude, lng: c.longitude }; if (street) street.go({ center: [spot.lng, spot.lat] }); moved(); }, () => { hint.hidden = false; hint.textContent = t('noPlace'); }, { enableHighAccuracy: true, timeout: 12000 });
  }
}
