import { create } from 'zustand';
import type { Point } from '@/api/types';

/** The exact pickup point while an offer or a shop is being filled in. Leaves the phone only with the form. */
export const usePickedPlace = create<{ at: Point | null; set: (at: Point | null) => void }>((set) => ({
  at: null,
  set: (at) => set({ at }),
}));
