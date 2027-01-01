import { governorates, type GovernorateCode } from '@/theme/governorates';
import { outlines, SYRIA } from './syria.gen';

export { SYRIA };

/** Damascus is a city inside its own countryside: too small to press or to hold a number, so it gets a round mark. */
export const CITY: GovernorateCode = 'SY-DI';
export const CITY_RADIUS = 38;

type Spot = readonly [number, number];
const corners = (path: string): Spot[] =>
  [...path.matchAll(/(\d+) (\d+)/g)].map(([, x, y]) => [Number(x), Number(y)] as const);

const contains = (ring: readonly Spot[], [x, y]: Spot): boolean =>
  ring.reduce((odd, [ax, ay], i) => {
    const [bx, by] = ring[(i || ring.length) - 1];
    return ay > y !== by > y && x < ((bx - ax) * (y - ay)) / (by - ay) + ax ? !odd : odd;
  }, false);

const rings = governorates.map(({ code }) => ({
  code,
  parts: outlines[code].path.split('M').filter(Boolean).map(corners),
}));
const apart = (a: Spot, b: Spot) => Math.hypot(a[0] - b[0], a[1] - b[1]);

/** The governorate under a finger, in the drawing's own measure; the nearest one beside the coast and the borders. */
export function governorateAt(spot: Spot): GovernorateCode {
  if (apart(spot, outlines[CITY].at) <= CITY_RADIUS * 1.3) return CITY;
  const inside = rings.find(({ parts }) => parts.some((ring) => contains(ring, spot)));
  if (inside) return inside.code;
  const nearest = rings
    .flatMap(({ code, parts }) => parts.flat().map((corner) => ({ code, away: apart(corner, spot) })))
    .reduce((best, one) => (one.away < best.away ? one : best));
  return nearest.code;
}
