import type { Digits, Language } from '@/state/preferences';
import type { PluralForm } from './types';

/**
 * Syria stays on UTC+3 all year since 2022. The offset is fixed here on purpose: old Android phones carry
 * a time-zone table that still moves Damascus to summer/winter time and would be an hour off.
 */
const DAMASCUS_OFFSET_MS = 3 * 60 * 60 * 1000;
const DAY_MS = 24 * 60 * 60 * 1000;

const ARABIC_ZERO = 0x0660;

/** Turns ٠-٩ and Persian ۰-۹ into 0-9, so typed numbers work with any keyboard. */
export const toLatinDigits = (text: string): string =>
  text.replace(/[\u0660-\u0669\u06F0-\u06F9]/g, (d) => String(d.charCodeAt(0) & 0xf));

export const withDigits = (text: string, digits: Digits): string =>
  digits === 'arab' ? text.replace(/[0-9]/g, (d) => String.fromCharCode(ARABIC_ZERO + Number(d))) : text;

/** 1250 -> 1,250. Prices are whole pounds unless they carry a real fraction. */
export function groupNumber(value: number): string {
  const [whole, fraction] = (Number.isInteger(value) ? String(value) : value.toFixed(2)).split('.');
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  return fraction && Number(fraction) ? `${grouped}.${fraction}` : grouped;
}

export function pluralForm(language: Language, n: number): PluralForm {
  if (n === 1) return 'one';
  if (language === 'en') return 'other';
  if (n === 2) return 'two';
  const rest = n % 100;
  if (rest >= 3 && rest <= 10) return 'few';
  return rest >= 11 ? 'many' : 'other';
}

export type DayPart = 'afterMidnight' | 'morning' | 'noon' | 'afternoon' | 'evening';

export interface ClockTime {
  text: string;
  part: DayPart;
  weekday: number;
  /** Days since the epoch in Damascus, for "today / tomorrow". */
  day: number;
  /** day/month/year */
  date: string;
}

export function damascusClock(at: Date): ClockTime {
  const local = new Date(at.getTime() + DAMASCUS_OFFSET_MS);
  const hour = local.getUTCHours();
  const part: DayPart =
    hour < 5
      ? 'afterMidnight'
      : hour < 12
        ? 'morning'
        : hour < 15
          ? 'noon'
          : hour < 18
            ? 'afternoon'
            : 'evening';
  return {
    text: `${hour % 12 || 12}:${String(local.getUTCMinutes()).padStart(2, '0')}`,
    part,
    weekday: local.getUTCDay(),
    day: Math.floor(local.getTime() / DAY_MS),
    date: `${local.getUTCDate()}/${local.getUTCMonth() + 1}/${local.getUTCFullYear()}`,
  };
}

export type Distance = { unit: 'metres' | 'kilometres'; value: number };

/** Rounded the way people speak: 280 m, 1.2 km, 14 km. */
export function roundDistance(metres: number): Distance {
  const rounded = Math.max(10, Math.round(metres / 10) * 10);
  if (rounded < 1000) return { unit: 'metres', value: rounded };
  const km = metres / 1000;
  return { unit: 'kilometres', value: km < 10 ? Math.round(km * 10) / 10 : Math.round(km) };
}

/** Today's date in Damascus as YYYY-MM-DD, moved by whole days. */
export const damascusDay = (at: Date, plusDays = 0): string =>
  new Date(at.getTime() + DAMASCUS_OFFSET_MS + plusDays * DAY_MS).toISOString().slice(0, 10);

/** Whole days from today in Damascus to a calendar day; negative when it has passed. */
export const daysUntil = (day: string, now: Date): number =>
  Math.round((Date.parse(day) - Date.parse(damascusDay(now))) / DAY_MS);
