import { toLatinDigits } from '@/i18n/format';

/** Same rule as the API: 09xxxxxxxx, 9639..., 00963... or +963..., with Arabic or Latin digits. */
export function syrianPhone(text: string): string | null {
  const digits = toLatinDigits(text).replace(/[^\d]/g, '').replace(/^00/, '').replace(/^0/, '963');
  return /^9639\d{8}$/.test(digits) ? `+${digits}` : null;
}

/** A shop's own number may be a landline, such as 021 222 3333. No account can have one. */
export function shopPhone(text: string): string | null {
  const landline = /^(?:\+963|00963|963|0)([1-5]\d{7,8})$/.exec(
    toLatinDigits(text).replace(/[\s().\u200e\u200f\u202a-\u202e\u2066-\u2069-]/g, ''),
  );
  return syrianPhone(text) ?? (landline && `+963${landline[1]}`);
}

/** +963933123456 as people type it: 0933123456. */
export const localPhone = (phone: string): string => phone.replace(/^\+963/, '0');

/**
 * The same number to read: 0933 123 456. Its groups are held together left to right, because in an Arabic
 * line the spaces would otherwise put them in the opposite order.
 */
export const phoneText = (phone: string): string =>
  `\u2066${localPhone(phone).replace(/^(09\d{2}|0[1-5]\d)(\d{3})(\d{3,4})$/, '$1 $2 $3')}\u2069`;

/** An address keeps its own direction inside an Arabic sentence. */
export const isolate = (text: string): string => `\u2068${text}\u2069`;

/** A long address breaks after its @, not in the middle of a word. For reading only. */
export const breakable = (email: string): string => email.replace('@', '@\u200b');

export const looksLikeEmail = (text: string): boolean => /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(text.trim());

/** A typed amount: digits with an optional fraction, Arabic digits and separators included. */
export function amount(text: string): number | null {
  const clean = toLatinDigits(text)
    .replace(/٫/g, '.')
    .replace(/[٬,\s]/g, '');
  if (!/^\d{1,10}(\.\d{1,2})?$/.test(clean)) return null;
  return Number(clean);
}

/** YYYY-MM-DD, or null when there is no such day. */
export function calendarDay(day: string, month: string, year: string): string | null {
  const [d, m, y] = [Number(day), Number(month), Number(year.length === 2 ? `20${year}` : year)];
  if (!(y >= 2000 && y < 2100)) return null;
  const date = new Date(Date.UTC(y, m - 1, d));
  if (date.getUTCFullYear() !== y || date.getUTCMonth() !== m - 1 || date.getUTCDate() !== d) return null;
  return date.toISOString().slice(0, 10);
}
