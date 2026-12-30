import { ApiError } from '../api/client';
import { GOVERNORATES } from '../governorates';
import { ar } from './ar';
import { en } from './en';

export type Language = 'ar' | 'en';
export type StringKey = keyof typeof ar;
type Values = Record<string, string | number>;

const tables = { ar, en };

export function createI18n(language: Language) {
  const table = tables[language];
  const numbers = new Intl.NumberFormat('en');
  const clock = new Intl.DateTimeFormat(language === 'ar' ? 'ar-SY-u-nu-latn' : 'en-GB', {
    timeZone: 'Asia/Damascus',
    day: 'numeric',
    month: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
  const days = new Intl.DateTimeFormat('en-GB', { timeZone: 'UTC', day: 'numeric', month: 'numeric' });
  const weekday = new Intl.DateTimeFormat(language === 'ar' ? 'ar-SY-u-nu-latn' : 'en-GB', {
    timeZone: 'UTC',
    weekday: 'long',
  });
  const months = new Intl.DateTimeFormat(language === 'ar' ? 'ar-SY-u-nu-latn' : 'en-GB', {
    timeZone: 'UTC',
    month: 'long',
    year: 'numeric',
  });
  const t = (key: StringKey, values: Values = {}): string =>
    table[key].replace(/\{(\w+)\}/g, (whole, name: string) => {
      const value = values[name];
      if (value === undefined) return whole;
      return typeof value === 'number' ? numbers.format(value) : value;
    });
  /** The word for a value from the API. A value this version does not know is shown as it is, never hidden. */
  const word = (group: string, value: string): string => {
    const key = `${group}.${value}`;
    return key in table ? table[key as StringKey] : value;
  };
  return {
    language,
    t,
    word,
    number: (value: number) => numbers.format(value),
    time: (at: string | null) => (at ? clock.format(new Date(at)) : t('common.none')),
    /** A calendar day such as "2026-12-30". */
    day: (at: string, short = false) =>
      short ? days.format(new Date(at)) : `${weekday.format(new Date(at))} ${days.format(new Date(at))}`,
    month: (at: string) => months.format(new Date(at)),
    governorate: (code: string | null): string => {
      const found = GOVERNORATES.find((item) => item.code === code);
      return found ? found[language] : (code ?? t('common.none'));
    },
    error: (error: unknown): string => {
      const code = error instanceof ApiError ? error.code : 'UNKNOWN';
      const key = `error.${code}`;
      return key in table && code !== 'UNKNOWN' ? table[key as StringKey] : t('error.UNKNOWN', { code });
    },
  };
}
export type I18n = ReturnType<typeof createI18n>;
