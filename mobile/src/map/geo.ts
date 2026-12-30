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
