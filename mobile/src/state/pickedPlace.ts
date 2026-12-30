import { create } from 'zustand';
import type { GeoAddress, Point, StreetNear } from '@/api/types';

/** What was found around a chosen point, so that nobody types what the map already knows. */
export interface Around {
  streets: StreetNear[];
  quarter: string | null;
  near: GeoAddress['near'];
  /** The street that was pressed. */
  street: string | null;
}
export interface PickedPlace {
  at: Point | null;
  around: Around | null;
  set: (at: Point | null, around?: Around | null) => void;
}

/** The exact pickup point while an offer or a shop is being filled in. Leaves the phone only with the form. */
export const usePickedPlace = create<PickedPlace>((set) => ({
  at: null,
  around: null,
  set: (at, around = null) => set({ at, around }),
}));
