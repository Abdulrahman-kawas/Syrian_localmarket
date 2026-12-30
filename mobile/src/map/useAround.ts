import { useQuery } from '@tanstack/react-query';
import { api } from '@/api/endpoints';
import type { GeoAddress, Point } from '@/api/types';
import { useSettled } from '@/lib/useSettled';
import type { Under } from './under';

const NOBODY: GeoAddress['near'] = [];

/** About one metre: the pin does not come to rest more exactly than that. */
const exactly = (at: Point): Point => ({
  lat: Math.round(at.lat * 1e5) / 1e5,
  lng: Math.round(at.lng * 1e5) / 1e5,
});

/** The streets, the quarter and the shops at a point. Names the server does not know come from the map itself. */
export function useAround(at: Point | null, under: Under | null) {
  // Asked once the map lies still.
  const point = useSettled(at && exactly(at), 300);
  const answer = useQuery({
    queryKey: ['around', point],
    queryFn: ({ signal }) => api.geoAddress(point as Point, signal),
    enabled: point !== null,
    // The map's own names stand in meanwhile, so nobody waits for a second try.
    retry: false,
    gcTime: 5 * 60_000,
  });
  const known = answer.data;
  return {
    streets: known?.streets.length ? known.streets : (under?.streets ?? []),
    quarter: known?.quarter ?? under?.quarter ?? null,
    near: known?.near ?? NOBODY,
    supported: known?.supported ?? true,
    /** False until something is known about this point. */
    settled: under !== null || answer.isSuccess,
  };
}
