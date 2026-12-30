import type { FeatureCollection, Point as GeoPoint } from 'geojson';
import type { ExpressionSpecification, Map as Engine } from 'maplibre-gl';
import type { MapCluster, MapPlace, ShopPin } from '@/api/types';
import { icons, type IconName } from '@/components/icons';
import { groupPins, offersIn, worldPoint } from './group';

export interface PinColors {
  /** Sale: the governorate's deep colour. Free: its light one. */
  sale: string;
  onSale: string;
  free: string;
  onFree: string;
  /** A shop without an offer today. */
  idle: string;
  onIdle: string;
  /** Around every pin, so it stands off the streets. */
  edge: string;
  selected: string;
  radius: number;
  fonts: { digits: string; name: string };
  name: string;
  halo: string;
}
export interface Pins {
  places: MapPlace[];
  /** What the server sends instead when there are too many places to list. */
  clusters: MapCluster[];
  /** Every shop of the view. One with an offer already has its pin among the places. */
  shops: ShopPin[];
  /** Beside the name of a shop that nobody has checked yet. */
  unchecked: string;
  /** Key of a place: the pin that holds it is marked. */
  selected: string | null;
}

export const PIN_LAYERS = ['pins', 'clusters', 'shops'];
/** From these zooms on, shops without an offer show, and what they are called. */
export const SHOPS_FROM = 14;
const NAMES_FROM = 16;
const SIZE = 36;
const TAIL = 8;
const CLUSTER = 46;
const MARK = 13;
const SPOT = 24;
const PIN_BOX = { width: SIZE + 2, height: SIZE + TAIL };

type Look = 'sale' | 'free' | 'both';
const lookOf = (count: number, free: number): Look =>
  free === 0 ? 'sale' : free === count ? 'free' : 'both';

/**
 * A picture's name says everything needed to draw it, number included. Written by the map itself, the numbers of
 * covered pins would show through the pins above them.
 */
const imageId = (who: 'shop' | 'home' | 'cluster', look: Look, on: boolean, count: number, checked = false) =>
  [who, look, on ? 'on' : 'off', count, checked ? 'checked' : ''].join(' ').trim();

/** The map's engine tears words apart at marks such as the shadda. They read as well without. */
const drawn = (text: string) => text.replace(/[\u064b-\u0652]/g, '');

/** Everything the map draws above the streets, as one list. Texts and pictures are chosen by properties. */
export function pinFeatures(
  { places, clusters, shops, unchecked, selected }: Pins,
  me: { lat: number; lng: number } | null,
  zoom: number,
): FeatureCollection<GeoPoint> {
  const at = (lng: number, lat: number): GeoPoint => ({ type: 'Point', coordinates: [lng, lat] });
  const known = new Set(places.map(({ key }) => key));
  return {
    type: 'FeatureCollection',
    features: [
      ...groupPins(places, (place) => worldPoint(place, zoom), PIN_BOX).map((group) => {
        const [first, ...others] = group.places;
        const { all, free } = offersIn(group.places);
        const on = group.places.some((place) => place.key === selected);
        return {
          type: 'Feature' as const,
          geometry: at(first.lng, first.lat),
          properties: {
            kind: 'place',
            keys: JSON.stringify(group.places.map((place) => place.key)),
            image: imageId(
              first.kind === 'provider' ? 'shop' : 'home',
              lookOf(all, free),
              on,
              all,
              others.length === 0 && first.verified,
            ),
            on,
            name: others.length === 0 ? drawn(first.name ?? '') : '',
            note: others.length === 0 && first.kind === 'provider' && !first.verified ? drawn(unchecked) : '',
            order: on ? 0 : 1,
          },
        };
      }),
      ...shops
        .filter(({ id }) => !known.has(id))
        .map((shop) => ({
          type: 'Feature' as const,
          geometry: at(shop.lng, shop.lat),
          properties: {
            kind: 'shop',
            keys: JSON.stringify([shop.id]),
            image: `spot ${shop.live_offers ? 'live' : 'idle'} ${shop.id === selected ? 'on' : 'off'}`,
            name: drawn(shop.name),
            note: shop.verified ? '' : drawn(unchecked),
            // Where two would cover each other, the one with an offer stays.
            order: shop.id === selected ? 0 : shop.live_offers ? 1 : 2,
          },
        })),
      ...clusters.map((cluster) => ({
        type: 'Feature' as const,
        geometry: at(cluster.lng, cluster.lat),
        properties: {
          kind: 'cluster',
          image: imageId('cluster', lookOf(cluster.count, cluster.free_count), false, cluster.count),
          box: JSON.stringify(cluster.bbox),
        },
      })),
      ...(me
        ? [
            {
              type: 'Feature' as const,
              geometry: at(me.lng, me.lat),
              properties: { kind: 'me', image: 'me' },
            },
          ]
        : []),
    ],
  };
}

function canvas(width: number, height: number, draw: (pen: CanvasRenderingContext2D) => void) {
  const scale = Math.min(3, Math.max(2, window.devicePixelRatio || 1));
  const sheet = document.createElement('canvas');
  sheet.width = width * scale;
  sheet.height = height * scale;
  const pen = sheet.getContext('2d');
  if (!pen) return null;
  pen.scale(scale, scale);
  draw(pen);
  return { image: pen.getImageData(0, 0, sheet.width, sheet.height), scale };
}

function drawIcon(
  pen: CanvasRenderingContext2D,
  name: IconName,
  color: string,
  x: number,
  y: number,
  px: number,
) {
  pen.save();
  pen.translate(x, y);
  pen.scale(px / 24, px / 24);
  pen.strokeStyle = color;
  pen.lineWidth = 2.2;
  pen.stroke(new Path2D(icons[name]));
  pen.restore();
}

function block(
  pen: CanvasRenderingContext2D,
  look: Look,
  c: PinColors,
  size: number,
  outline: string,
  tail: boolean,
) {
  const shape = new Path2D();
  shape.roundRect(2, 2, size - 4, size - 4, Math.min(c.radius, size / 2 - 2));
  if (tail) {
    shape.moveTo(size / 2 - 7, size - 3);
    shape.lineTo(size / 2, size + TAIL - 3);
    shape.lineTo(size / 2 + 7, size - 3);
    shape.closePath();
  }
  pen.lineJoin = 'round';
  pen.lineWidth = 4;
  pen.strokeStyle = outline;
  pen.stroke(shape);
  pen.fillStyle = look === 'free' ? c.free : c.sale;
  pen.fill(shape);
  if (look === 'both') {
    // Both at one address: a course of the free colour along the bottom.
    pen.save();
    pen.clip(shape);
    pen.fillStyle = c.free;
    pen.fillRect(0, size * 0.76, size, size);
    pen.restore();
  }
}

function write(
  pen: CanvasRenderingContext2D,
  text: string,
  c: PinColors,
  ink: string,
  px: number,
  at: number,
) {
  pen.font = `${px}px ${c.fonts.digits}, sans-serif`;
  pen.textAlign = 'center';
  pen.textBaseline = 'middle';
  pen.fillStyle = ink;
  pen.fillText(text, at, at);
}

/** Draws the picture its name asks for. */
function drawImage(id: string, c: PinColors) {
  if (id === 'me') {
    return canvas(24, 24, (pen) => {
      pen.beginPath();
      pen.arc(12, 12, 8, 0, Math.PI * 2);
      pen.lineWidth = 4;
      pen.strokeStyle = c.edge;
      pen.fillStyle = c.selected;
      pen.stroke();
      pen.fill();
    });
  }
  if (id.startsWith('spot')) {
    const [, state, marked] = id.split(' ');
    return canvas(SPOT, SPOT, (pen) => {
      const [ground, mark] = state === 'live' ? [c.sale, c.onSale] : [c.idle, c.onIdle];
      const shape = new Path2D();
      shape.roundRect(2, 2, SPOT - 4, SPOT - 4, Math.min(c.radius, 6));
      pen.lineWidth = 3;
      pen.strokeStyle = marked === 'on' ? c.selected : c.edge;
      pen.stroke(shape);
      pen.fillStyle = ground;
      pen.fill(shape);
      drawIcon(pen, 'shop', mark, 6, 6, 12);
    });
  }
  const [who, look, on, digits, checked] = id.split(' ') as [
    'shop' | 'home' | 'cluster',
    Look,
    string,
    string,
    string?,
  ];
  const count = Number(digits);
  const ink = look === 'free' ? c.onFree : c.onSale;
  const outline = on === 'on' ? c.selected : c.edge;
  // The strip of the second colour takes the lower quarter.
  const lift = look === 'both' ? 3 : 0;
  if (who === 'cluster') {
    return canvas(CLUSTER, CLUSTER, (pen) => {
      block(pen, look, c, CLUSTER, outline, false);
      const text = count > 999 ? '999+' : String(count);
      pen.translate(0, -lift);
      write(pen, text, c, ink, text.length > 3 ? 14 : 17, CLUSTER / 2);
    });
  }
  return canvas(SIZE, SIZE + TAIL, (pen) => {
    block(pen, look, c, SIZE, outline, true);
    pen.save();
    // The mark takes a corner, so what stands in the middle makes a little room.
    pen.translate(checked ? -3 : 0, checked ? 3 : -lift);
    if (count > 1) write(pen, count > 99 ? '99+' : String(count), c, ink, 16, SIZE / 2);
    else drawIcon(pen, who === 'shop' ? 'shop' : 'give', ink, 9, 9, 18);
    pen.restore();
    if (checked) {
      pen.fillStyle = c.edge;
      pen.fillRect(SIZE - MARK - 2, 0, MARK + 2, MARK + 2);
      pen.fillStyle = c.selected;
      pen.fillRect(SIZE - MARK, 0, MARK, MARK);
      drawIcon(pen, 'check', c.edge, SIZE - MARK + 2, 2, MARK - 4);
    }
  });
}

/** Pictures are drawn when the map first needs them. */
export function drawPinsFor(map: Engine, colors: PinColors): void {
  map.setMissingStyleImageResolver((id) => {
    const drawn = drawImage(id, colors);
    if (drawn) map.addImage(id, drawn.image, { pixelRatio: drawn.scale });
  });
}

/** Puts our layers on top of the streets, once per style. */
export function addPins(map: Engine, c: PinColors): void {
  if (map.getSource('pins')) return;
  map.addSource('pins', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
  map.addLayer({
    id: 'me',
    type: 'symbol',
    source: 'pins',
    filter: ['==', ['get', 'kind'], 'me'],
    layout: { 'icon-image': 'me', 'icon-allow-overlap': true, 'icon-ignore-placement': true },
  });
  const nameAndNote: ExpressionSpecification = [
    'format',
    ['get', 'name'],
    {},
    ['case', ['==', ['get', 'note'], ''], '', ['concat', '\n', ['get', 'note']]],
    { 'font-scale': 0.85 },
  ];
  const words = { 'text-color': c.name, 'text-halo-color': c.halo, 'text-halo-width': 1.5 };
  map.addLayer({
    id: 'shops',
    type: 'symbol',
    source: 'pins',
    minzoom: SHOPS_FROM,
    filter: ['==', ['get', 'kind'], 'shop'],
    layout: {
      'icon-image': ['get', 'image'],
      'symbol-sort-key': ['get', 'order'],
      'text-field': ['step', ['zoom'], '', NAMES_FROM, nameAndNote],
      'text-font': [c.fonts.name],
      'text-size': 12,
      'text-anchor': 'top',
      'text-offset': [0, 1.1],
      'text-padding': 1,
      'text-max-width': 9,
      'text-optional': true,
    },
    paint: words,
  });
  map.addLayer({
    id: 'clusters',
    type: 'symbol',
    source: 'pins',
    filter: ['==', ['get', 'kind'], 'cluster'],
    layout: {
      'icon-image': ['get', 'image'],
      'icon-allow-overlap': true,
    },
  });
  map.addLayer({
    id: 'pin-name',
    type: 'symbol',
    source: 'pins',
    minzoom: 13.5,
    filter: ['==', ['get', 'kind'], 'place'],
    layout: {
      'text-field': ['step', ['zoom'], ['get', 'name'], NAMES_FROM, nameAndNote],
      'text-font': [c.fonts.name],
      'text-size': 13,
      'text-anchor': 'top',
      'text-offset': [0, 0.35],
      'text-padding': 1,
      'text-max-width': 8,
    },
    paint: words,
  });
  map.addLayer({
    id: 'pins',
    type: 'symbol',
    source: 'pins',
    filter: ['==', ['get', 'kind'], 'place'],
    layout: {
      'icon-image': ['get', 'image'],
      'icon-anchor': 'bottom',
      // Its own name stands close under it: any room around the picture would push that name off the map.
      'icon-padding': 0,
      // Pins are always drawn, and names of streets and towns step aside for them.
      'icon-allow-overlap': true,
      'symbol-sort-key': ['*', -1, ['get', 'order']],
    },
  });
}
