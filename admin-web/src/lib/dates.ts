/** Calendar days as the API writes them ("2026-12-30"), always days in Damascus. */
const DAY = 86_400_000;
const inDamascus = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Damascus' });

export const dayOf = (at: Date): string => inDamascus.format(at);
export const addDays = (day: string, days: number): string =>
  new Date(Date.parse(day) + days * DAY).toISOString().slice(0, 10);
const daysBetween = (from: string, to: string) => Math.round((Date.parse(to) - Date.parse(from)) / DAY);

export interface Month {
  /** "2026-11" */
  key: string;
  from: string;
  to: string;
}
/** An offer lives a week at most, so a month is complete about 8 days after its end (docs/CONTRACT.md 14.5). */
const CLOSES_AFTER = 8;

/** Whole months that can be exported by now, the newest first. */
export function closedMonths(today: string, many: number): Month[] {
  const [year = 0, month = 1] = addDays(today, -CLOSES_AFTER).split('-').map(Number);
  return Array.from({ length: many }, (_, n) => {
    const first = new Date(Date.UTC(year, month - 2 - n, 1)).toISOString().slice(0, 10);
    const last = new Date(Date.UTC(year, month - 1 - n, 0)).toISOString().slice(0, 10);
    return { key: first.slice(0, 7), from: first, to: last };
  });
}

export interface Bar {
  day: string;
  handed: number;
  offers: number;
}
/** One bar for each day, the empty ones too; for long ranges one for each week, named after its first day. */
export function spread(
  from: string,
  to: string,
  rows: readonly Bar[],
  most = 62,
): { step: 1 | 7; bars: Bar[] } {
  const days = daysBetween(from, to) + 1;
  if (!(days > 0)) return { step: 1, bars: [] };
  const step = days > most ? 7 : 1;
  const bars = Array.from({ length: Math.ceil(days / step) }, (_, n) => ({
    day: addDays(from, n * step),
    handed: 0,
    offers: 0,
  }));
  for (const row of rows) {
    const bar = bars[Math.floor(daysBetween(from, row.day) / step)];
    if (!bar) continue;
    bar.handed += row.handed;
    bar.offers += row.offers;
  }
  return { step, bars };
}
