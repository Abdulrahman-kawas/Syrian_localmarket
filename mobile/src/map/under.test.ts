import { metresTo, underPin, type Feature } from './under';

const AT = { lat: 33.5138, lng: 36.2985 };
const metre = 1 / 110_574;
/** A street from west to east, so many metres north of the pin. */
const street = (name: string, north: number, more: Record<string, string> = {}): Feature => ({
  geometry: {
    type: 'LineString',
    coordinates: [
      [36.29, AT.lat + north * metre],
      [36.31, AT.lat + north * metre],
    ],
  },
  properties: { name, ...more },
});
const place = (name: string, north: number, kind = 'suburb'): Feature => ({
  geometry: { type: 'Point', coordinates: [AT.lng, AT.lat + north * metre] },
  properties: { class: kind, 'name:ar': name },
});

describe('what lies under the pin', () => {
  it('measures to the nearest spot of a line, also beyond its end', () => {
    const line = [
      [AT.lng, AT.lat],
      [AT.lng, AT.lat + 100 * metre],
    ];
    expect(metresTo(line, { lat: AT.lat + 50 * metre, lng: AT.lng })).toBeCloseTo(0);
    expect(metresTo(line, { lat: AT.lat + 130 * metre, lng: AT.lng })).toBeCloseTo(30, 0);
    expect(metresTo([], AT)).toBe(Infinity);
  });
  it('names at most three streets, nearest first, and none further than 60 m', () => {
    const found = underPin(
      [street('ج', 40), street('أ', -10), street('هـ', 59), street('ب', 20), street('بعيد', 61)],
      [],
      AT,
    );
    expect(found.streets.map(({ name_ar, distance_m }) => [name_ar, distance_m])).toEqual([
      ['أ', 10],
      ['ب', 20],
      ['ج', 40],
    ]);
  });
  it('counts the pieces of one street once, with invisible marks in the name as well', () => {
    const { streets } = underPin([street('شارع بغداد', 30), street('شارع بغداد\u200f', 12)], [], AT);
    expect(streets).toEqual([{ name_ar: 'شارع بغداد', name_en: null, distance_m: 12 }]);
  });
  it('takes the Arabic name first and passes roads without a name', () => {
    const { streets } = underPin(
      [street('Baghdad St', 5, { 'name:ar': 'شارع بغداد', 'name:en': 'Baghdad Street' }), street('', 1)],
      [],
      AT,
    );
    expect(streets).toEqual([{ name_ar: 'شارع بغداد', name_en: 'Baghdad Street', distance_m: 5 }]);
  });
  it('knows the nearest quarter, but no town and nothing far away', () => {
    expect(underPin([], [place('الشعلان', 900), place('الصالحية', 400)], AT).quarter).toBe('الصالحية');
    expect(underPin([], [place('دمشق', 10, 'city'), place('المزة', 1600)], AT).quarter).toBeNull();
  });
});
