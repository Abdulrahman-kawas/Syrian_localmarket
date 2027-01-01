// The street map: our own drawing over open data, in the green of the site, light and dark.
// The engine (vendor/) is loaded only when a street map is opened.
import { SHAPES, SHEET } from './syria.js';
import { CODES } from './words.js';

const EDGE = [35.614, 32.312, 42.377, 37.319];  // west, south, east, north of SHEET
const back = ([x, y]) => [EDGE[0] + x / SHEET[0] * (EDGE[2] - EDGE[0]), EDGE[3] - y / SHEET[1] * (EDGE[3] - EDGE[1])];
const COUNTRY = { type: 'FeatureCollection', features: CODES.map((code) => ({ type: 'Feature', properties: { code }, geometry: { type: 'MultiPolygon', coordinates: SHAPES[code][0].split('Z').filter(Boolean).map((r) => { const ring = r.slice(1).split('L').map((p) => back(p.trim().split(/[ ,]+/).map(Number))); return [[...ring, ring[0]]]; }) } })) };
const calm = matchMedia('(prefers-reduced-motion: reduce)');
const mix = (a, b, k) => '#' + [1, 3, 5].map((i) => Math.round(parseInt(a.slice(i, i + 2), 16) * (1 - k) + parseInt(b.slice(i, i + 2), 16) * k).toString(16).padStart(2, '0')).join('');

export const colours = (dark) => {
  const deep = '#0B5A47', light = '#9BE3B6', pair = '#A5E6BD';
  return dark
    ? { land: '#141C1D', town: '#192324', building: '#263234', green: '#1B3026', water: '#173441', road: '#36454A', main: mix('#3E5055', light, .25), edge: '#0E1516', border: '#5B6B6B', label: '#E8EEEC', soft: '#A6B4B1', deep: light, on: '#14201F', free: pair, onFree: '#14201F', line: '#141C1D', idle: '#6D7C7C' }
    : { land: '#F3F1EA', town: '#ECE9E0', building: '#DDD8CC', green: '#D3E4C6', water: '#B4D8E4', road: '#FFFFFF', main: mix('#FFFFFF', pair, .45), edge: '#D2CCBE', border: '#96907F', label: '#1C2827', soft: '#56625F', deep, on: '#FFFFFF', free: pair, onFree: '#14201F', line: '#FFFFFF', idle: '#7C8886' };
};

function drawing(tiles, c, lang, dark) {
  const from = (layer) => ({ source: 'base', 'source-layer': layer }), kind = (...n) => ['in', ['get', 'class'], ['literal', n]];
  const wide = (...stops) => ['interpolate', ['exponential', 1.5], ['zoom'], ...stops.flat()];
  const name = lang === 'ar' ? ['coalesce', ['get', 'name:ar'], ['get', 'name'], ['get', 'name:en']] : ['coalesce', ['get', 'name:en'], ['get', 'name:latin'], ['get', 'name']];
  const words = (size, bold) => ({ 'text-field': name, 'text-font': [bold ? 'Plex Bold' : 'Plex'], 'text-size': size }), ink = (color) => ({ 'text-color': color, 'text-halo-color': c.land, 'text-halo-width': 1.6 });
  const roads = [['street', ['minor', 'service', 'path'], wide([12, .5], [15, 5], [18, 20]), 12, c.road], ['avenue', ['secondary', 'tertiary'], wide([9, .6], [13, 3.5], [18, 26]), 8.5, c.road], ['highway', ['motorway', 'trunk', 'primary'], wide([6, .8], [12, 4], [18, 32]), 5.5, c.main]];
  const road = ([id, classes, w, minzoom, color], edge) => ({ id: edge ? `${id}-edge` : id, type: 'line', ...from('transportation'), minzoom, filter: kind(...classes), layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: edge ? { 'line-color': c.edge, 'line-gap-width': w, 'line-width': 1 } : { 'line-color': color, 'line-width': w } });
  const strong = (navigator.hardwareConcurrency ?? 2) >= 4 && (navigator.deviceMemory ?? 4) >= 4;
  return {
    version: 8, light: { anchor: 'viewport', intensity: dark ? .2 : .35 },
    sources: { country: { type: 'geojson', data: COUNTRY }, ...(tiles ? { base: tiles } : {}) },
    layers: [
      { id: 'land', type: 'background', paint: { 'background-color': c.land } },
      { id: 'country', type: 'fill', source: 'country', paint: { 'fill-color': c.deep, 'fill-opacity': tiles ? ['interpolate', ['linear'], ['zoom'], 6, .16, 10, 0] : .14 } },
      { id: 'country-line', type: 'line', source: 'country', paint: { 'line-color': c.deep, 'line-opacity': .55, 'line-width': 1.4 } },
      ...(tiles ? [
        { id: 'town', type: 'fill', ...from('landuse'), filter: kind('residential', 'suburb', 'neighbourhood', 'commercial', 'industrial'), paint: { 'fill-color': c.town } },
        { id: 'green', type: 'fill', ...from('landcover'), filter: kind('wood', 'grass', 'farmland'), paint: { 'fill-color': c.green, 'fill-opacity': .6 } },
        { id: 'park', type: 'fill', ...from('park'), paint: { 'fill-color': c.green } },
        { id: 'water', type: 'fill', ...from('water'), paint: { 'fill-color': c.water } },
        { id: 'river', type: 'line', ...from('waterway'), paint: { 'line-color': c.water, 'line-width': wide([8, .8], [14, 3], [18, 12]) } },
        ...roads.map((r) => road(r, true)), ...roads.map((r) => road(r)),
        { id: 'building', type: 'fill', ...from('building'), minzoom: 15, ...(strong ? { maxzoom: 16.2 } : {}), paint: { 'fill-color': c.building } },
        ...(strong ? [{ id: 'building-3d', type: 'fill-extrusion', ...from('building'), minzoom: 16.2, paint: { 'fill-extrusion-color': c.building, 'fill-extrusion-opacity': .82, 'fill-extrusion-base': ['coalesce', ['get', 'render_min_height'], 0], 'fill-extrusion-height': ['interpolate', ['linear'], ['zoom'], 16.2, 0, 16.8, ['coalesce', ['get', 'render_height'], 6]] } }] : []),
        { id: 'border', type: 'line', ...from('boundary'), filter: ['<=', ['get', 'admin_level'], 2], paint: { 'line-color': c.border, 'line-width': 1.4, 'line-dasharray': [3, 2] } },
        { id: 'chosen-street', type: 'line', ...from('transportation_name'), filter: ['==', ['get', 'name'], ' '], layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': c.deep, 'line-opacity': .55, 'line-width': wide([13, 4], [18, 20]) } },
        { id: 'street-name', type: 'symbol', ...from('transportation_name'), minzoom: 13.5, layout: { ...words(['interpolate', ['linear'], ['zoom'], 14, 12, 18, 16]), 'symbol-placement': 'line', 'symbol-spacing': 320 }, paint: ink(c.soft) },
        { id: 'landmark', type: 'symbol', ...from('poi'), minzoom: 15.5, filter: kind('place_of_worship', 'hospital', 'pharmacy', 'school', 'college', 'park', 'bakery'), layout: { ...words(12), 'text-max-width': 8 }, paint: ink(c.soft) },
        { id: 'water-name', type: 'symbol', ...from('water_name'), layout: words(12), paint: { ...ink(c.soft), 'text-halo-color': c.water } },
        { id: 'quarter', type: 'symbol', ...from('place'), minzoom: 11.5, filter: kind('suburb', 'quarter', 'neighbourhood', 'hamlet'), layout: { ...words(['interpolate', ['linear'], ['zoom'], 11, 12, 16, 15], true), 'text-max-width': 7 }, paint: ink(c.soft) },
        { id: 'town-name', type: 'symbol', ...from('place'), minzoom: 8, maxzoom: 15, filter: kind('town', 'village'), layout: words(['interpolate', ['linear'], ['zoom'], 8, 12, 14, 16]), paint: ink(c.label) },
        { id: 'city-name', type: 'symbol', ...from('place'), maxzoom: 14, filter: kind('city'), layout: words(['interpolate', ['linear'], ['zoom'], 5, 13, 12, 22], true), paint: ink(c.label) },
      ] : []),
    ],
  };
}

// Pins are drawn when the map first needs one. Their name says what they look like: look|text|mark|on
function pin(id, c) {
  const [look, text, mark, on] = id.split('|'), k = 2, pen = document.createElement('canvas').getContext('2d'), size = look === 'many' ? 17 : 15; pen.font = `600 ${size}px Plex, sans-serif`;
  const make = (w, h, draw) => { pen.canvas.width = w * k; pen.canvas.height = h * k; pen.scale(k, k); pen.font = `600 ${size}px Plex, sans-serif`; pen.direction = /[\u0600-\u06ff]/.test(text) ? 'rtl' : 'ltr'; pen.textAlign = 'center'; pen.textBaseline = 'middle'; draw(); return pen.getImageData(0, 0, w * k, h * k); };
  if (look === 'me') return make(34, 34, () => { for (const [r, f] of [[17, c.deep + '33'], [10, c.line], [7, c.deep]]) { pen.beginPath(); pen.arc(17, 17, r, 0, 7); pen.fillStyle = f; pen.fill(); } });
  if (look === 'dot') return make(20, 20, () => { pen.beginPath(); pen.arc(10, 10, 7, 0, 7); pen.fillStyle = on ? c.deep : c.idle; pen.strokeStyle = c.line; pen.lineWidth = 3; pen.stroke(); pen.fill(); });
  const face = look === 'free' ? c.free : c.deep, ink = look === 'free' ? c.onFree : c.on, w = Math.ceil(pen.measureText(text).width) + (mark ? 40 : 24), h = look === 'many' ? 40 : 32, W = Math.max(w, h) + 8, tail = look === 'many' ? 0 : 7;
  return make(W, h + 8 + tail, () => {
    const s = new Path2D(); s.roundRect(4, 4, W - 8, h, look === 'many' ? h / 2 : 11); if (tail) { s.moveTo(W / 2 - 7, h + 3); s.lineTo(W / 2, h + 4 + tail); s.lineTo(W / 2 + 7, h + 3); }
    pen.lineJoin = 'round'; pen.lineWidth = on ? 6 : 3; pen.strokeStyle = on ? c.label : c.line; pen.stroke(s); pen.fillStyle = face; pen.fill(s); pen.fillStyle = ink; pen.fillText(text, W / 2 + (mark ? 8 : 0), 4 + h / 2 + 1);
    if (mark) { pen.lineWidth = 2.6; pen.strokeStyle = ink; pen.lineCap = 'round'; pen.beginPath(); pen.moveTo(13, 21); pen.lineTo(17, 25); pen.lineTo(24, 15.5); pen.stroke(); }
  });
}

const clean = (name) => name?.replace(/[\u200e\u200f\u202a-\u202e\u2066-\u2069]/g, '').trim();  // invisible marks that some map names carry
// The streets of the fourteen cities, kept beside this page (streets/), for when the map server cannot be reached: a slow line, a
// page that may not call other sites. Small packs, read only where somebody looks. Made by tools/streets.py from OpenStreetMap.
const packs = {}; let kept = null;
const packOf = (z, x, y) => z < 9 ? 'country' : z < 12 ? `8_${x >> z - 8}_${y >> z - 8}` : z < 14 ? `11_${x >> z - 11}_${y >> z - 11}` : `12_${x >> 2}_${y >> 2}`;
const file = (name) => packs[name] ??= fetch(new URL(`streets/${name}.json`, document.baseURI)).then((r) => { if (!r.ok) throw Error(r.status); return r.json(); }).catch((e) => { delete packs[name]; throw e; });
const NONE = 'no tile here';  // the map then goes on showing the coarser tile above it
async function ownTile({ url }) {
  const [z, x, y] = url.split('://')[1].split('/').map(Number), name = packOf(z, x, y); kept ??= file('index').then((l) => new Set(l));
  const tile = (await kept).has(name) && (await file(name))[`${z}/${x}/${y}`]; if (!tile) throw Error(NONE);
  return { data: await new Response(new Blob([Uint8Array.from(atob(tile), (c) => c.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer() };
}
const OWN = { type: 'vector', tiles: ['streets://{z}/{x}/{y}'], minzoom: 5, maxzoom: 14, attribution: '<a href="https://openfreemap.org">OpenFreeMap</a> <a href="https://www.openmaptiles.org/">© OpenMapTiles</a> <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap</a>' };
/** The map server if it answers within three seconds, else our own packs. */
const source = async (tiles) => { if (!tiles) return OWN; try { const r = await fetch(tiles, { signal: AbortSignal.timeout(3000) }); if (r.ok) return { type: 'vector', url: tiles }; } catch {} return OWN; };

let engine = null;
const load = () => engine ??= (async () => {
  if (!document.querySelector('link[href$="maplibre-gl.css"]')) document.head.append(Object.assign(document.createElement('link'), { rel: 'stylesheet', href: 'vendor/maplibre-gl.css' }));
  const face = [new FontFace('Plex Bold', 'url(fonts/ibm-plex-sans-arabic-arabic-600.woff2)', { unicodeRange: 'U+0600-06FF, U+0750-077F, U+FB50-FDFF, U+FE70-FEFC' }), new FontFace('Plex Bold', 'url(fonts/ibm-plex-sans-arabic-latin-600.woff2)', { unicodeRange: 'U+0000-00FF, U+2000-206F' })];
  face.forEach((f) => document.fonts.add(f));
  const [m] = await Promise.all([import('../vendor/maplibre-gl.mjs'), ...['Plex', '600 14px Plex', 'Plex Bold'].map((f) => document.fonts.load(f.includes('px') ? f : `14px "${f}"`, 'شارع A1').catch(() => {}))]);
  m.setWorkerUrl(new URL('vendor/maplibre-gl-worker.mjs', document.baseURI).href); m.addProtocol('streets', ownTile); return m;
})().catch((e) => { engine = null; throw e; });

const empty = { type: 'FeatureCollection', features: [] };
/** The furthest zoom out at which a box still shows less than a tenth of a degree: that is when the server names the shops. */
export const zoomFor = (box, least = 13.4) => Math.max(least, Math.log2(Math.max(box.clientWidth, box.clientHeight * 1.2) * 360 / (512 * .096)));
/** look: {dark, lang}. names: from which zoom on the shops carry their names. calm: the page scrolls past the map; these are its hints.
    on: {move(box, zoom), pick(properties), street(name), slow()}. */
export async function streetMap(box, { tiles, note, look, center, zoom = 12.5, names = 15.5, calm: hints, on = {} }) {
  const [{ Map, AttributionControl }, found] = await Promise.all([load(), source(tiles)]); tiles = found; let c = colours(look.dark), points = empty, circle = empty, dead = false;
  const map = new Map({ container: box, style: drawing(tiles, c, look.lang, look.dark), center: [center.lng, center.lat], zoom, minZoom: 5, maxZoom: 19, maxPitch: 65, attributionControl: false, fadeDuration: 120, cooperativeGestures: !!hints, locale: hints ?? {} });
  map.addControl(new AttributionControl({ compact: true, customAttribution: tiles ? undefined : note }), look.lang === 'ar' ? 'bottom-left' : 'bottom-right');
  const images = () => map.setMissingStyleImageResolver((id) => { if (id.includes('|')) map.addImage(id, pin(id, c), { pixelRatio: 2 }); });
  const ours = () => {
    if (map.getSource('ours')) return; map.addSource('reach', { type: 'geojson', data: circle }); map.addSource('ours', { type: 'geojson', data: points });
    map.addLayer({ id: 'reach', type: 'fill', source: 'reach', paint: { 'fill-color': c.deep, 'fill-opacity': .14 } }); map.addLayer({ id: 'reach-line', type: 'line', source: 'reach', paint: { 'line-color': c.deep, 'line-width': 2 } });
    map.addLayer({ id: 'pins', type: 'symbol', source: 'ours', layout: {
      'icon-image': ['get', 'image'], 'icon-anchor': ['case', ['==', ['get', 'tail'], 1], 'bottom', 'center'], 'icon-allow-overlap': true, 'symbol-sort-key': ['get', 'order'],
      'text-field': ['step', ['zoom'], '', names, ['coalesce', ['get', 'name'], '']], 'text-font': ['Plex Bold'], 'text-size': 13, 'text-anchor': 'top', 'text-offset': ['case', ['==', ['get', 'tail'], 1], ['literal', [0, .25]], ['literal', [0, .8]]], 'text-max-width': 9, 'text-optional': true,
    }, paint: { 'text-color': c.label, 'text-halo-color': c.land, 'text-halo-width': 1.6 } });
  };
  images(); map.on('style.load', ours);
  let slow = setTimeout(() => { if (tiles.url && !map.isSourceLoaded('base')) on.slow?.(); }, 9000);
  map.on('error', (e) => { if (e.sourceId === 'base' && !dead && e.error?.message !== NONE) { dead = true; clearTimeout(slow); on.slow?.(); } });
  const near = (e, layers) => map.queryRenderedFeatures([[e.point.x - 8, e.point.y - 8], [e.point.x + 8, e.point.y + 8]], { layers: layers.filter((l) => map.getLayer(l)) });
  map.on('click', (e) => { const [p] = near(e, ['pins']); if (p) return on.pick?.(p.properties); const [s] = near(e, ['street-name', 'chosen-street']); if (s) on.street?.(clean(s.properties['name:ar'] ?? s.properties.name), s.properties.name, e.lngLat); });
  map.on('mousemove', (e) => { map.getCanvas().style.cursor = near(e, ['pins', 'street-name']).length ? 'pointer' : ''; });
  const moved = () => { const [[w, s], [e, n]] = map.getBounds().toArray(); on.move?.([w, s, e, n], map.getZoom(), map.getCenter()); };
  map.on('moveend', moved); map.once('load', moved);
  const go = (o) => map[calm.matches ? 'jumpTo' : 'flyTo']({ speed: 1.6, curve: 1.3, ...o });
  return {
    map, go,
    pins(list) { points = { type: 'FeatureCollection', features: list.map(({ lat, lng, ...properties }) => ({ type: 'Feature', properties, geometry: { type: 'Point', coordinates: [lng, lat] } })) }; map.getSource('ours')?.setData(points); },
    /** A circle of `km` around a point. */
    reach({ lat, lng }, km) { const r = km / 110.574, wide = Math.cos(lat * Math.PI / 180); circle = { type: 'Feature', properties: {}, geometry: { type: 'Polygon', coordinates: [Array.from({ length: 73 }, (_, i) => [lng + r * Math.cos(i * Math.PI / 36) / wide, lat + r * Math.sin(i * Math.PI / 36)])] } }; map.getSource('reach')?.setData(circle); },
    look(next) { look = next; c = colours(look.dark); map.setStyle(drawing(dead ? null : tiles, c, look.lang, look.dark), { diff: false }); },
    colourStreet(name) { if (map.getLayer('chosen-street')) map.setFilter('chosen-street', ['==', ['get', 'name'], name ?? ' ']); },
    tilt() { map.easeTo(map.getPitch() > 10 || Math.abs(map.getBearing()) > 1 ? { pitch: 0, bearing: 0 } : { pitch: 58, bearing: -18, zoom: Math.max(map.getZoom(), 16.6) }); },
    // The names of the streets under a point, from the tiles themselves: nearest first, none further than 60 m.
    streetsAt({ lat, lng }) {
      if (dead || !tiles || !map.getSource('base')) return []; const kx = 111320 * Math.cos(lat * Math.PI / 180), ky = 110574, best = {};
      for (const { geometry: g, properties: p } of map.querySourceFeatures('base', { sourceLayer: 'transportation_name' })) {
        const n = clean(p['name:ar'] ?? p.name); if (!n) continue;
        for (const line of g.type === 'LineString' ? [g.coordinates] : g.type === 'MultiLineString' ? g.coordinates : []) for (let i = 1; i < line.length; i++) {
          const [ax, ay, bx, by] = [(line[i - 1][0] - lng) * kx, (line[i - 1][1] - lat) * ky, (line[i][0] - lng) * kx, (line[i][1] - lat) * ky], l = (bx - ax) ** 2 + (by - ay) ** 2, t = l ? Math.max(0, Math.min(1, -(ax * (bx - ax) + ay * (by - ay)) / l)) : 0, d = Math.hypot(ax + t * (bx - ax), ay + t * (by - ay));
          if (d <= 60 && d < (best[n]?.distance_m ?? 61)) best[n] = { name_ar: n, name_en: p['name:en'] ?? null, distance_m: Math.round(d) };
        }
      }
      return Object.values(best).sort((a, b) => a.distance_m - b.distance_m).slice(0, 3);
    },
    remove() { clearTimeout(slow); map.remove(); },
  };
}
