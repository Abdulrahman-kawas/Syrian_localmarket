import { useMemo } from 'react';
import { usePreferences, type Digits, type Language } from '@/state/preferences';
import { ar } from './ar';
import { isolate } from './bidi';
import { en } from './en';
import { damascusClock, groupNumber, pluralForm, roundDistance, withDigits } from './format';
import type { PluralKey, StringKey, Strings } from './types';

export type { PluralKey, StringKey } from './types';
export type Direction = 'rtl' | 'ltr';

const tables: Record<Language, Strings> = { ar, en };
export const directionOf = (language: Language): Direction => (language === 'ar' ? 'rtl' : 'ltr');

type Values = Record<string, string | number>;

export interface I18n {
  language: Language;
  direction: Direction;
  t: (key: StringKey, values?: Values) => string;
  /** Short facts in one line, with the comma of the language. Empty ones are left out. */
  list: (parts: readonly (string | null | undefined | false)[]) => string;
  /** Picks the right plural and fills {n}. */
  count: (key: PluralKey, n: number) => string;
  number: (value: number) => string;
  price: (value: number) => string;
  /** `approximate` is for homes, whose exact place is never shown. */
  distance: (metres: number, approximate?: boolean) => string;
  time: (at: Date) => string;
  until: (at: Date, now: Date) => string;
  /** "today 6:00 pm", "Wednesday 12:00 pm", or a date when it is further away than a week. */
  moment: (at: Date, now: Date) => string;
  /** A pickup window, with the day named once: "from now until 1:00 pm". */
  range: (from: Date, to: Date, now: Date) => string;
  /** A calendar day from the API (YYYY-MM-DD) as day/month/year; the year is left out on request. */
  date: (day: string, short?: boolean) => string;
  /** Shows a code exactly as typed, in the user's digits. */
  digits: (text: string) => string;
}

export function createI18n(language: Language, digits: Digits): I18n {
  const table = tables[language];
  const direction = directionOf(language);
  const show = (text: string) => withDigits(text, digits);
  const fill = (template: string, values: Values = {}) =>
    template.replace(/\{(\w+)\}/g, (whole, name: string) => {
      const value = values[name];
      if (value === undefined) return whole;
      return typeof value === 'number' ? show(groupNumber(value)) : isolate(value, direction);
    });

  const t: I18n['t'] = (key, values) => fill(table[key], values);
  const count: I18n['count'] = (key, n) => {
    const forms = table[key];
    return fill(forms[pluralForm(language, n)] ?? forms.other, { n });
  };
  const time: I18n['time'] = (at) => {
    const clock = damascusClock(at);
    return t(`time.${clock.part}`, { time: show(clock.text) });
  };

  const moment: I18n['moment'] = (at, now) => {
    const clock = damascusClock(at);
    const days = clock.day - damascusClock(now).day;
    if (days === 0) return t('time.today', { time: time(at) });
    if (days === 1) return t('time.tomorrow', { time: time(at) });
    if (days === -1) return t('time.yesterday', { time: time(at) });
    const day = Math.abs(days) < 7 ? t(`day.${clock.weekday as 0}`) : show(clock.date);
    return t('time.onDay', { day, time: time(at) });
  };

  return {
    language,
    direction,
    t,
    list: (parts) =>
      parts
        .filter((part): part is string => Boolean(part))
        .map((part) => isolate(part, direction))
        .join(language === 'ar' ? '، ' : ', '),
    count,
    number: (value) => show(groupNumber(value)),
    price: (value) => t('unit.price', { n: value }),
    distance: (metres, approximate = false) => {
      const { unit, value } = roundDistance(metres);
      const text = t(`unit.${unit}`, { n: show(String(value)) });
      return approximate ? t('unit.about', { value: text }) : text;
    },
    time,
    until: (at, now) => {
      if (at <= now) return t('time.closed');
      const days = damascusClock(at).day - damascusClock(now).day;
      if (days === 0) return t('time.until', { time: time(at) });
      if (days === 1) return t('time.untilTomorrow', { time: time(at) });
      return t('time.untilDay', { day: t(`day.${damascusClock(at).weekday as 0}`) });
    },
    moment,
    range: (from, to, now) => {
      const first = from > now ? from : now;
      const sameDay = damascusClock(first).day === damascusClock(to).day;
      return t('time.range', {
        from: from > now ? moment(from, now) : t('time.now'),
        to: sameDay ? time(to) : moment(to, now),
      });
    },
    date: (day, short = false) => {
      const [year, month, date] = day.split('-').map(Number);
      return show(short ? `${date}/${month}` : `${date}/${month}/${year}`);
    },
    digits: show,
  };
}

export function useI18n(): I18n {
  const language = usePreferences((s) => s.language);
  const digits = usePreferences((s) => s.digits);
  return useMemo(() => createI18n(language, digits), [language, digits]);
}
