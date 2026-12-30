/**
 * Arabic words as people type them, made equal: without marks, with one form of alef, yeh and teh marbuta, and
 * without the article. The server does the same (backend/app/core/arabic.py); this one only picks from a list the
 * phone already has.
 */
const MARKS =
  /[\u0610-\u061a\u0621\u0640\u064b-\u065f\u0670\u06d6-\u06ed\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]/g;
const FROM = 'آأإٱىةؤئکیہ٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹';
const TO = 'ااااي\u0647\u0648يكي\u064701234567890123456789';
const LETTERS = new Map([...FROM].map((letter, index) => [letter, TO[index]]));
const ARTICLE = /^(?:[وفبك]?[اٱ]ل|لل)(?=..)/;

export function foldWords(text: string): string[] {
  return text
    .normalize('NFKC')
    .replace(MARKS, '')
    .split(/[^\p{L}\p{N}]+/u)
    .filter(Boolean)
    .map((word) => [...word.replace(ARTICLE, '')].map((letter) => LETTERS.get(letter) ?? letter).join(''))
    .map((word) => word.toLowerCase());
}

/** True when every typed word begins some word of the name, in any order. */
export function matchesWords(name: string, typed: string): boolean {
  const words = foldWords(name);
  const wanted = foldWords(typed);
  return wanted.length > 0 && wanted.every((want) => words.some((word) => word.startsWith(want)));
}
