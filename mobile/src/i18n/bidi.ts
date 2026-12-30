import type { Direction } from '.';

const RLM = '\u200F';
const LRM = '\u200E';
const STRONG = /[A-Za-z\u00C0-\u024F]|[\u0590-\u05FF\u0620-\u064A\u0671-\u06D3\u0750-\u077F]/;
const RTL = /[\u0590-\u05FF\u0620-\u064A\u0671-\u06D3\u0750-\u077F]/;

const LTR = /[A-Za-z\u00C0-\u024F]/;
const ISOLATE = '\u2068';
const END = '\u2069';

/**
 * Holds a name in the other script together. Without this the words around it change places:
 * "Sakbeh, 30 left" with an Arabic shop name in the middle came out with the number beside the shop.
 */
export const isolate = (text: string, direction: Direction): string =>
  (direction === 'rtl' ? LTR : RTL).test(text) ? ISOLATE + text + END : text;

/**
 * Platforms guess a line's direction from its first letter outside such held parts, so an Arabic line that
 * starts with a number can come out reversed. An invisible mark in front settles it. Text somebody wrote in
 * the other script stays on this side of the screen but keeps its own order, with the full stop at its end.
 */
export function anchorDirection(text: string, direction: Direction): string {
  const first = text.replace(/\u2068[^\u2069]*\u2069/g, '').match(STRONG)?.[0];
  const guess = first === undefined ? null : RTL.test(first) ? 'rtl' : 'ltr';
  if (guess === direction || text === '') return text;
  return (direction === 'rtl' ? RLM : LRM) + (guess === null ? text : ISOLATE + text + END);
}
