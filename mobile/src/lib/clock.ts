import { kv } from '@/state/kv';

/**
 * Codes and deadlines run on the server's clock, because phone clocks are often wrong. The offset is learned
 * from every answer that carries `server_time` and is kept for offline use.
 */
const KEY = 'clock.offset';
let offset = Number(kv.get(KEY)) || 0;

export function learnServerTime(serverTime: string, sentAt: number, receivedAt: number): void {
  const server = Date.parse(serverTime);
  if (Number.isNaN(server)) return;
  // The server sends whole seconds, so half a second is the fair guess for the part it cut off.
  const next = Math.round(server + 500 - (sentAt + receivedAt) / 2);
  if (Math.abs(next - offset) < 1000) return;
  offset = next;
  kv.set(KEY, String(offset));
}

export const serverNow = (): Date => new Date(Date.now() + offset);
export const serverUnix = (): number => (Date.now() + offset) / 1000;
/** The contract's timestamp: UTC, whole seconds. */
export const toTs = (at: Date): string => `${at.toISOString().slice(0, 19)}Z`;
