import * as Crypto from 'expo-crypto';
import { kv } from '@/state/kv';

export const newId = (): string => Crypto.randomUUID();

const KEY = 'device.id';
let cached: string | null = null;

/** Random per install. The API stores it on claims for the admin trace and never blocks anybody by it. */
export function deviceId(): string {
  cached ??= kv.get(KEY);
  if (!cached) {
    cached = newId();
    kv.set(KEY, cached);
  }
  return cached;
}
