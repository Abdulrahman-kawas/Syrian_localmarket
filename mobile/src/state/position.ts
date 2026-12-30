import * as Location from 'expo-location';
import { create } from 'zustand';
import { api } from '@/api/endpoints';
import type { Coverage, Point } from '@/api/types';
import { isGovernorateCode } from '@/theme/governorates';
import { usePreferences } from './preferences';

type Status = 'unknown' | 'asking' | 'ok' | 'denied' | 'failed' | 'unsupported';

interface Position {
  status: Status;
  /** Where the user is, rounded to about ten metres. Kept in memory only. */
  at: Point | null;
  coverage: Coverage | null;
  /** Asks for permission if needed. Resolves to the status it ended with. */
  locate: () => Promise<Status>;
  forget: () => void;
}

/** Four decimals: enough for "300 m away", and the exact spot never leaves the phone. */
export const roundPoint = (at: Point): Point => ({
  lat: Math.round(at.lat * 1e4) / 1e4,
  lng: Math.round(at.lng * 1e4) / 1e4,
});

/** A GPS that never answers must not leave the button spinning. */
const giveUp = (ms: number) =>
  new Promise<never>((_, reject) => setTimeout(() => reject(new Error('no position')), ms));

export async function readPosition(): Promise<{ at: Point; accuracy: number }> {
  const recent = await Location.getLastKnownPositionAsync({ maxAge: 5 * 60_000, requiredAccuracy: 200 });
  const found =
    recent ??
    (await Promise.race([
      Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced }),
      giveUp(15_000),
    ]));
  const { latitude, longitude, accuracy } = found.coords;
  return { at: { lat: latitude, lng: longitude }, accuracy: Math.round(accuracy ?? 0) };
}

export const usePosition = create<Position>((set) => ({
  status: 'unknown',
  at: null,
  coverage: null,
  locate: async () => {
    const end = (status: Status) => {
      set({ status });
      return status;
    };
    set({ status: 'asking' });
    try {
      const permission = await Location.requestForegroundPermissionsAsync();
      if (!permission.granted) return end('denied');
      const at = roundPoint((await readPosition()).at);
      const coverage = await api.coverage(at);
      if (!coverage.supported) {
        set({ coverage, at: null });
        return end('unsupported');
      }
      set({ at, coverage });
      if (isGovernorateCode(coverage.governorate)) {
        usePreferences.getState().update({ governorate: coverage.governorate });
      }
      return end('ok');
    } catch {
      return end('failed');
    }
  },
  forget: () => set({ status: 'unknown', at: null }),
}));

/** On start: use the position only if the user already agreed to it earlier. */
export async function locateQuietly(): Promise<void> {
  const permission = await Location.getForegroundPermissionsAsync().catch(() => null);
  if (permission?.granted) await usePosition.getState().locate();
}
