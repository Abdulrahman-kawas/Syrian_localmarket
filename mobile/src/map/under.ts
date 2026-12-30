import type { Point, StreetNear } from '@/api/types';

/** The part of a map feature that is needed here. The engine's own type holds much more. */
export interface Feature {
  geometry: { type: string; coordinates?: unknown };
  properties: Record<string, unknown> | null;
}
export interface Under {
  streets: StreetNear[];
  quarter: string | null;
}

/** The same limits as the server's own answer. */
const REACH_M = 60;
const MOST = 3;
const QUARTER_M = 1500;
const QUARTERS = new Set(['suburb', 'quarter', 'neighbourhood', 'hamlet']);

/** Some names on open maps carry invisible direction marks, which would make two streets out of one. */
export const plainName = (name: unknown): string =>
  typeof name === 'string' ? name.replace(/[\u200e\u200f\u202a-\u202e\u2066-\u2069]/g, '').trim() : '';

const scaleAt = ({ lat }: Point) => ({ x: 111_320 * Math.cos((lat * Math.PI) / 180), y: 110_574 });

/** Metres from a point to the nearest spot of a line. */
export function metresTo(line: readonly (readonly number[])[], at: Point): number {
  const scale = scaleAt(at);
  const flat = line.map(([lng, lat]) => [(lng - at.lng) * scale.x, (lat - at.lat) * scale.y] as const);
  let best = flat.length > 0 ? Math.hypot(...flat[0]) : Infinity;
  for (let i = 1; i < flat.length; i++) {
    const [[ax, ay], [bx, by]] = [flat[i - 1], flat[i]];
    const [dx, dy] = [bx - ax, by - ay];
    const length = dx * dx + dy * dy;
    const along = length ? Math.max(0, Math.min(1, -(ax * dx + ay * dy) / length)) : 0;
    best = Math.min(best, Math.hypot(ax + along * dx, ay + along * dy));
  }
  return best;
}

const linesOf = ({ geometry: { type, coordinates } }: Feature): number[][][] =>
  type === 'LineString'
    ? [coordinates as number[][]]
    : type === 'MultiLineString'
      ? (coordinates as number[][][])
      : [];

/**
 * What the map itself knows about the point under the pin: used when the server has no street names for it. The map
 * is cut into tiles, so one street comes in several pieces.
 */
export function underPin(streets: readonly Feature[], places: readonly Feature[], at: Point): Under {
  const near = new Map<string, StreetNear>();
  for (const street of streets) {
    const { properties } = street;
    const name = plainName(properties?.['name:ar']) || plainName(properties?.name);
    if (!name) continue;
    const distance = Math.round(Math.min(Infinity, ...linesOf(street).map((line) => metresTo(line, at))));
    if (distance > REACH_M || distance >= (near.get(name)?.distance_m ?? Infinity)) continue;
    near.set(name, {
      name_ar: name,
      name_en: plainName(properties?.['name:en']) || null,
      distance_m: distance,
    });
  }
  let quarter: string | null = null;
  let reach = QUARTER_M;
  for (const { geometry, properties } of places) {
    if (geometry.type !== 'Point' || !QUARTERS.has(String(properties?.class))) continue;
    const distance = metresTo([geometry.coordinates as number[]], at);
    if (distance >= reach) continue;
    reach = distance;
    quarter = plainName(properties?.['name:ar']) || plainName(properties?.name) || null;
  }
  return {
    streets: [...near.values()].sort((a, b) => a.distance_m - b.distance_m).slice(0, MOST),
    quarter,
  };
}
