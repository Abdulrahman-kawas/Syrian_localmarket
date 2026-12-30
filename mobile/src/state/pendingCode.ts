import { kv } from './kv';

/**
 * A code that is on its way. Small phones close this app while its owner reads the mail; whoever comes back finds
 * the place for the code, not the empty start.
 */
export interface PendingCode {
  email: string;
  /** Milliseconds on this phone's own clock. */
  until: number;
  againAt: number;
  devCode: string | null;
}

const KEY = 'pendingCode.v1';

export function loadPendingCode(now = Date.now()): PendingCode | null {
  try {
    const saved = JSON.parse(kv.get(KEY) || 'null') as Partial<PendingCode> | null;
    if (typeof saved?.email !== 'string' || typeof saved.until !== 'number' || saved.until <= now)
      return null;
    return {
      email: saved.email,
      until: saved.until,
      againAt: saved.againAt ?? 0,
      devCode: saved.devCode ?? null,
    };
  } catch {
    return null;
  }
}
export const savePendingCode = (pending: PendingCode | null): void =>
  kv.set(KEY, pending ? JSON.stringify(pending) : '');
