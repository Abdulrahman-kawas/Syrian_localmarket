import type { StringKey } from '@/i18n';

export type LeadDigit = 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9;

/**
 * Each first digit has one fixed picture, so someone who does not read numbers can match tomato to tomato.
 * Changing a picture would confuse people who learnt it: treat this table as permanent.
 */
export const pictos: Record<LeadDigit, { source: number; label: StringKey }> = {
  1: { source: require('../../assets/pictos/p1.webp'), label: 'picto.1' },
  2: { source: require('../../assets/pictos/p2.webp'), label: 'picto.2' },
  3: { source: require('../../assets/pictos/p3.webp'), label: 'picto.3' },
  4: { source: require('../../assets/pictos/p4.webp'), label: 'picto.4' },
  5: { source: require('../../assets/pictos/p5.webp'), label: 'picto.5' },
  6: { source: require('../../assets/pictos/p6.webp'), label: 'picto.6' },
  7: { source: require('../../assets/pictos/p7.webp'), label: 'picto.7' },
  8: { source: require('../../assets/pictos/p8.webp'), label: 'picto.8' },
  9: { source: require('../../assets/pictos/p9.webp'), label: 'picto.9' },
};

/** null when the number has no picture (it starts with 0, or is not a number). */
export function leadDigit(code: string): LeadDigit | null {
  const first = Number(code[0]);
  return first >= 1 && first <= 9 ? (first as LeadDigit) : null;
}

/**
 * Puts the nine numbers in phone-key order by first digit, so every picture always sits in the same place.
 * null when they are not exactly one number per first digit 1-9: then the screen must offer typing instead.
 */
export function arrangeTiles(codes: readonly string[]): string[] | null {
  if (codes.length !== 9) return null;
  const slots = new Map(codes.map((code) => [leadDigit(code), code]));
  if (slots.size !== 9 || slots.has(null)) return null;
  return ([1, 2, 3, 4, 5, 6, 7, 8, 9] as const).map((digit) => slots.get(digit) as string);
}
