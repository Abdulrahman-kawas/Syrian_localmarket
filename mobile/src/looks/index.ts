import { ablaq } from './ablaq/tokens';
import type { LookTokens } from './types';

/** All looks this build can wear. `looks/parts.ts` lists the same names. */
export const looks = { ablaq } satisfies Record<string, LookTokens>;
export type LookName = keyof typeof looks;

/** The one place that decides how the app looks. */
const CHOSEN: LookName = 'ablaq';

/** Builds with developer tools can open another look to compare: `EXPO_PUBLIC_LOOK`, or `?look=` on the web. */
function toCompare(): string | undefined {
  if (process.env.EXPO_PUBLIC_DEV_TOOLS !== '1') return undefined;
  if (typeof window === 'undefined' || !window.location?.search) {
    return globalThis.sessionStorage?.getItem('look') ?? process.env.EXPO_PUBLIC_LOOK;
  }
  const asked = new URLSearchParams(window.location.search).get('look');
  if (asked) window.sessionStorage.setItem('look', asked);
  return asked ?? window.sessionStorage.getItem('look') ?? process.env.EXPO_PUBLIC_LOOK;
}
const asked = toCompare();

export const lookName: LookName = asked && asked in looks ? (asked as LookName) : CHOSEN;
export const tokens: LookTokens = looks[lookName];
