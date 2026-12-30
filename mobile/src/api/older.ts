import type { Address, GeoHit, Point } from './types';
import { ApiError } from './client';

/*
 * For a server that does not have section 19 of the contract yet: an address goes as one line, a search by name
 * finds quarters and towns only, and shops without an offer are not on the map. Goes away with the last such server.
 */

const unknownRoute = (error: unknown): boolean => error instanceof ApiError && error.status === 404;
/** An older server reads only the line and passes over the parts; a newer one writes the line from the parts. */
export function withNote<I extends { address?: Address }>(input: I): I & { address_note?: string | null } {
  if (!input.address) return input;
  const { street, building, floor, landmark, quarter } = input.address;
  const line = [street, building, floor, landmark, quarter].filter(Boolean).join('، ');
  return { ...input, address_note: line || null };
}

/** What the caller gets instead where the route does not exist. */
export const orElse =
  <T>(instead: () => T | Promise<T>) =>
  async (error: unknown): Promise<T> => {
    if (!unknownRoute(error)) throw error;
    return instead();
  };

export const placeHits = (
  places: (Point & Pick<GeoHit, 'id' | 'name_ar' | 'governorate'> & { name_en: string })[],
): GeoHit[] =>
  places.map((place) => ({
    ...place,
    type: 'place',
    area: { name_ar: place.name_ar, name_en: place.name_en },
  }));
