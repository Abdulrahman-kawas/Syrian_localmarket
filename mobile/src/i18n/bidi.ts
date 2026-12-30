import type { Direction } from '.';

const RLM = '\u200F';
const LRM = '\u200E';
const STRONG = /[A-Za-z\u00C0-\u024F]|[\u0590-\u05FF\u0620-\u064A\u0671-\u06D3\u0750-\u077F]/;
const RTL = /[\u0590-\u05FF\u0620-\u064A\u0671-\u06D3\u0750-\u077F]/;

/**
 * Platforms guess a line's direction from its first letter, so an Arabic line that starts with a Latin name or
 * a number can come out reversed. An invisible mark in front settles it. Unchanged when the guess is right.
 */
export function anchorDirection(text: string, direction: Direction): string {
  const first = text.match(STRONG)?.[0];
  const guess = first === undefined ? null : RTL.test(first) ? 'rtl' : 'ltr';
  if (guess === direction || text === '') return text;
  return (direction === 'rtl' ? RLM : LRM) + text;
}
