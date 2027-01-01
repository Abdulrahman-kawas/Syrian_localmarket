import type { Point } from '@/api/types';

/** west, south, east, north */
export type Box = [number, number, number, number];

const KM_PER_DEGREE = 111.32;
const kmPerLng = (lat: number) => KM_PER_DEGREE * Math.cos((lat * Math.PI) / 180);

/** East and north of `from`, in kilometres. Flat-earth arithmetic: exact enough inside one city. */
export const offsetKm = (from: Point, to: Point) => ({
  east: (to.lng - from.lng) * kmPerLng(from.lat),
  north: (to.lat - from.lat) * KM_PER_DEGREE,
});

export function boxAround(at: Point, km: number): Box {
  const [dLng, dLat] = [km / kmPerLng(at.lat), km / KM_PER_DEGREE];
  return [at.lng - dLng, at.lat - dLat, at.lng + dLng, at.lat + dLat];
}

/** Rounded outwards to about ten metres, so that a trembling finger does not make a new request. */
export const roundBox = ([w, s, e, n]: Box): Box => {
  const step = 1e4;
  return [
    Math.floor(w * step) / step,
    Math.floor(s * step) / step,
    Math.ceil(e * step) / step,
    Math.ceil(n * step) / step,
  ];
};

export const metresBetween = (a: Point, b: Point): number => {
  const { east, north } = offsetKm(a, b);
  return Math.hypot(east, north) * 1000;
};

/** Degrees. The server lists the shops of at most this much at once. */
const SHOPS_SIDE = 0.1;
const SHOPS_STEP = 0.005;
/**
 * The box to ask shops for: rounded outwards to about half a kilometre, so that a walk along one street asks once
 * and not at every step. Of a window wider than allowed, its middle.
 */
export const shopBox = ([w, s, e, n]: Box): Box => {
  const side = (low: number, high: number) => {
    const middle = Math.round((low + high) / 2 / SHOPS_STEP);
    const most = SHOPS_SIDE / SHOPS_STEP / 2;
    const from = Math.max(Math.floor(low / SHOPS_STEP), middle - most);
    const to = Math.min(Math.ceil(high / SHOPS_STEP), middle + most);
    return [from, to].map((step) => Math.round(step * SHOPS_STEP * 1000) / 1000);
  };
  const [[west, east], [south, north]] = [side(w, e), side(s, n)];
  return [west, south, east, north];
};
