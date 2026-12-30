import type { MapPlace, Point } from '@/api/types';
import { offsetKm } from './geo';

/** Outer edge of the sketch, in kilometres. */
export const SCALES = [0.5, 1, 2, 5, 10, 25, 50];

export interface Spot {
  place: MapPlace;
  x: number;
  y: number;
}

/** Two rings to judge by: half way and at the edge. */
export const ringSteps = (km: number): number[] => [km / 2, km];

/**
 * Lays places out around `center`: x to the east, y to the south, in points. Without a chosen scale it takes the
 * smallest one that holds most of the places, so one far farm does not press everything else together.
 */
export function scatter(places: MapPlace[], center: Point, room: number, chosen: number | null) {
  const spots = places
    .map((place) => {
      const { east, north } = offsetKm(center, place);
      return { place, east, north, km: Math.hypot(east, north) };
    })
    .sort((a, b) => a.km - b.km);
  const most = spots[Math.ceil(spots.length * 0.7) - 1]?.km ?? 1;
  const km = chosen ?? SCALES.find((scale) => scale >= most) ?? SCALES[SCALES.length - 1];
  const pins: Spot[] = spots
    .filter((spot) => spot.km <= km)
    // Nearest last, so it lies on top.
    .reverse()
    .map(({ place, east, north }) => ({ place, x: (east / km) * room, y: (-north / km) * room }));
  return { pins, km, steps: SCALES };
}
