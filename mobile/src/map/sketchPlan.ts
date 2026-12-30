import type { MapPlace, Point } from '@/api/types';
import { offsetKm } from './geo';
import { groupPins, type PinGroup } from './group';

/** Outer edge of the sketch, in kilometres. */
export const SCALES = [0.5, 1, 2, 5, 10, 25, 50];

/** Two rings to judge by: half way and at the edge. */
export const ringSteps = (km: number): number[] => [km / 2, km];

/**
 * Lays places out around `center`: x to the east, y to the south, in points. Without a chosen scale it takes the
 * smallest one that holds most of the places, so one far farm does not press everything else together.
 */
export function scatter(places: MapPlace[], center: Point, room: number, chosen: number | null, pin: number) {
  const spots = places
    .map((place) => {
      const { east, north } = offsetKm(center, place);
      return { place, east, north, km: Math.hypot(east, north) };
    })
    .sort((a, b) => a.km - b.km);
  const most = spots[Math.ceil(spots.length * 0.7) - 1]?.km ?? 1;
  const km = chosen ?? SCALES.find((scale) => scale >= most) ?? SCALES[SCALES.length - 1];
  const on = new Map(spots.filter((spot) => spot.km <= km).map((spot) => [spot.place, spot]));
  const pins: PinGroup[] = groupPins(
    [...on.keys()],
    (place) => {
      const { east, north } = on.get(place) ?? { east: 0, north: 0 };
      return { x: (east / km) * room, y: (-north / km) * room };
    },
    { width: pin, height: pin },
  );
  return { pins, km, steps: SCALES };
}

const LABEL = { x: 46, y: 32 };
/** Room for the name of the middle beside its cross, or null when pins stand all around it. */
export function labelSpot(pins: readonly PinGroup[]): { x: number; y: number } | null {
  const spots = [
    { x: 0, y: 20 },
    { x: 0, y: -20 },
    { x: 44, y: 0 },
    { x: -44, y: 0 },
  ];
  return (
    spots.find((spot) =>
      pins.every((pin) => Math.abs(pin.x - spot.x) > LABEL.x || Math.abs(pin.y - spot.y) > LABEL.y),
    ) ?? null
  );
}
