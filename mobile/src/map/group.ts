import type { MapPlace, Point } from '@/api/types';

/** Places whose pins would cover each other on the screen: one pin stands for all of them. */
export interface PinGroup {
  /** Key of the place the pin stands on. */
  key: string;
  places: MapPlace[];
  x: number;
  y: number;
}

/**
 * Joins pins that would lie on each other. The busiest place of a group keeps its true position, so no pin points
 * at a spot without food, and two pins that remain never touch. `at` gives screen positions in points.
 */
export function groupPins(
  places: readonly MapPlace[],
  at: (place: MapPlace) => { x: number; y: number },
  size: { width: number; height: number },
): PinGroup[] {
  const groups: PinGroup[] = [];
  const byWeight = [...places].sort(
    (a, b) => b.listing_count - a.listing_count || (a.key < b.key ? -1 : a.key > b.key ? 1 : 0),
  );
  for (const place of byWeight) {
    const { x, y } = at(place);
    const near = groups.find(
      (group) => Math.abs(group.x - x) < size.width && Math.abs(group.y - y) < size.height,
    );
    if (near) near.places.push(place);
    else groups.push({ key: place.key, places: [place], x, y });
  }
  return groups;
}

export const offersIn = (places: readonly MapPlace[]) => ({
  all: places.reduce((sum, place) => sum + place.listing_count, 0),
  free: places.reduce((sum, place) => sum + place.free_count, 0),
});

/** Where a point lies on the flat web map, in points at this zoom. */
export function worldPoint({ lat, lng }: Point, zoom: number): { x: number; y: number } {
  const size = 512 * 2 ** zoom;
  const sin = Math.sin((lat * Math.PI) / 180);
  return {
    x: ((lng + 180) / 360) * size,
    y: (0.5 - Math.log((1 + sin) / (1 - sin)) / (4 * Math.PI)) * size,
  };
}
