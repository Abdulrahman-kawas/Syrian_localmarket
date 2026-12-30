import type { MapPlace } from '@/api/types';
import { tokens } from '@/looks';
import { boxAround, offsetKm, roundBox } from './geo';
import { groupPins, offersIn, worldPoint } from './group';
import { pinFeatures } from './pins';
import { labelSpot, scatter } from './sketchPlan';
import { mapStyle } from './style';

const HERE = { lat: 33.5138, lng: 36.2985 };
const place = (key: string, lat: number, lng: number, over: Partial<MapPlace> = {}): MapPlace => ({
  key,
  kind: 'provider',
  exact: true,
  name: key,
  provider_kind: 'bakery',
  listing_count: 1,
  free_count: 0,
  from_price: '40.00',
  listing_ids: [`l-${key}`],
  lat,
  lng,
  ...over,
});
const PIN = { width: 38, height: 44 };
/** Places all over a town, the same in every run. */
const town = Array.from({ length: 100 }, (_, n) =>
  place(`p${n}`, HERE.lat + (((n * 37) % 100) - 50) / 900, HERE.lng + (((n * 61) % 100) - 50) / 900, {
    listing_count: 1 + (n % 4),
    free_count: n % 2,
  }),
);

describe('pins that would cover each other', () => {
  it.each([10, 12, 13.25, 15, 18])('leave none overlapping and lose no place at zoom %s', (zoom) => {
    const groups = groupPins(town, (item) => worldPoint(item, zoom), PIN);
    expect(offersIn(groups.flatMap((group) => group.places)).all).toBe(offersIn(town).all);
    groups.forEach((a, i) =>
      groups.slice(i + 1).forEach((b) => {
        expect(Math.abs(a.x - b.x) >= PIN.width || Math.abs(a.y - b.y) >= PIN.height).toBe(true);
      }),
    );
  });
  it('come apart on the way in', () => {
    const count = (zoom: number) => groupPins(town, (item) => worldPoint(item, zoom), PIN).length;
    expect(count(10)).toBeLessThan(count(13));
    expect(count(18)).toBe(town.length);
  });
  it('stand on the busiest place, whatever order the server answers in', () => {
    const at = () => ({ x: 0, y: 0 });
    const [small, big] = [place('a', 1, 1), place('b', 1, 1, { listing_count: 5 })];
    expect(groupPins([small, big], at, PIN)).toEqual(groupPins([big, small], at, PIN));
    expect(groupPins([small, big], at, PIN)[0].key).toBe('b');
  });
});

describe('what the map is given', () => {
  const properties = (selected: string | null, zoom: number) =>
    pinFeatures(
      {
        places: [
          place('shop', HERE.lat, HERE.lng, { listing_count: 3 }),
          place('home', HERE.lat + 0.0001, HERE.lng, { kind: 'home_area', name: null, free_count: 1 }),
        ],
        clusters: [],
        selected,
      },
      null,
      zoom,
    ).features.map((feature) => feature.properties);

  it('shows one numbered pin for two neighbours, marked when either is open', () => {
    const [pin, ...others] = properties('home', 14);
    expect(others).toEqual([]);
    expect(pin).toMatchObject({ image: 'shop both on 4', name: '', on: true });
    expect(JSON.parse(String(pin?.keys))).toEqual(['shop', 'home']);
  });
  it('shows both with their names when there is room', () => {
    const pins = properties(null, 20);
    expect(pins.map((pin) => pin?.image)).toEqual(['shop sale off 3', 'home free off 1']);
    expect(pins[0]?.name).toBe('shop');
  });
});

describe('the sketch without a map', () => {
  it('puts north up and east right, true to scale', () => {
    const north = place('n', HERE.lat + 1 / 111.32, HERE.lng);
    const { pins, km } = scatter([north], HERE, 100, 2, 42);
    expect(km).toBe(2);
    expect(pins[0].x).toBeCloseTo(0);
    expect(pins[0].y).toBeCloseTo(-50);
    expect(offsetKm(HERE, { lat: HERE.lat, lng: HERE.lng + 0.1 }).east).toBeGreaterThan(9);
  });
  it('chooses the smallest scale that holds most places and leaves out what lies beyond', () => {
    const near = [1, 2, 3].map((n) => place(`n${n}`, HERE.lat + n / 1000, HERE.lng));
    const farm = place('farm', HERE.lat + 0.2, HERE.lng);
    const { pins, km } = scatter([...near, farm], HERE, 140, null, 42);
    expect(km).toBe(0.5);
    expect(pins.flatMap((pin) => pin.places).map(({ key }) => key)).not.toContain('farm');
  });
  it('writes the name of the middle where no pin stands', () => {
    const pin = (x: number, y: number) => ({ key: `${x}${y}`, places: [], x, y });
    expect(labelSpot([])).toEqual({ x: 0, y: 20 });
    expect(labelSpot([pin(0, 40)])).toEqual({ x: 0, y: -20 });
    expect(labelSpot([pin(0, 0)])).toBeNull();
  });
});

describe('requests and drawing', () => {
  it('asks for a box a little larger than the screen, the same for a trembling finger', () => {
    const box = boxAround(HERE, 2);
    const [w, s, e, n] = roundBox(box);
    expect(w <= box[0] && s <= box[1] && e >= box[2] && n >= box[3]).toBe(true);
    const moved = roundBox([box[0] + 1e-6, box[1] + 1e-6, box[2] - 1e-6, box[3] - 1e-6]);
    expect(moved).toEqual([w, s, e, n]);
  });
  it('names places in the reader’s language first, and asks nobody for fonts', () => {
    const fonts = { regular: 'A', bold: 'B' };
    const style = (language: 'ar' | 'en') =>
      JSON.stringify(
        mapStyle({ tiles: 'https://tiles.example/t.json', colors: tokens.map.light, language, fonts }),
      );
    expect(style('ar')).toContain('["coalesce",["get","name:ar"]');
    expect(style('en')).toContain('["coalesce",["get","name:en"]');
    expect(style('ar')).not.toContain('glyphs');
    expect(mapStyle({ tiles: null, colors: tokens.map.dark, language: 'ar', fonts }).layers).toHaveLength(1);
  });
});
