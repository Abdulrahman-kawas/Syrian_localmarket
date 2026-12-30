import { describe, expect, it } from 'vitest';
import { addDays, closedMonths, dayOf, spread } from './dates';

describe('days in Damascus', () => {
  it('begins the new day three hours before UTC does', () => {
    expect(dayOf(new Date('2026-12-30T20:59:00Z'))).toBe('2026-12-30');
    expect(dayOf(new Date('2026-12-30T21:00:00Z'))).toBe('2026-12-31');
  });
  it('counts over the ends of months and leap days', () => {
    expect(addDays('2027-01-01', -1)).toBe('2026-12-31');
    expect(addDays('2028-02-28', 1)).toBe('2028-02-29');
  });
});

describe('closed months', () => {
  it('leaves out the running month, and the last one until its offers have ended', () => {
    expect(closedMonths('2027-01-08', 1)[0]?.key).toBe('2026-11');
    expect(closedMonths('2027-01-09', 1)[0]).toEqual({
      key: '2026-12',
      from: '2026-12-01',
      to: '2026-12-31',
    });
  });
  it('goes back over a year with the right last days', () => {
    expect(closedMonths('2028-03-20', 3).map(({ to }) => to)).toEqual([
      '2028-02-29',
      '2028-01-31',
      '2027-12-31',
    ]);
  });
});

describe('one bar for each day', () => {
  const row = (day: string, handed: number) => ({ day, handed, offers: 1 });
  it('keeps the days on which nothing happened', () => {
    const { step, bars } = spread('2026-12-01', '2026-12-04', [row('2026-12-02', 5), row('2026-12-04', 1)]);
    expect(step).toBe(1);
    expect(bars.map(({ handed }) => handed)).toEqual([0, 5, 0, 1]);
  });
  it('adds long ranges up by the week and loses nothing', () => {
    const rows = Array.from({ length: 100 }, (_, n) => row(addDays('2026-09-01', n), 2));
    const { step, bars } = spread('2026-09-01', addDays('2026-09-01', 99), rows);
    expect(step).toBe(7);
    expect(bars).toHaveLength(15);
    expect(bars.reduce((sum, { handed }) => sum + handed, 0)).toBe(200);
  });
  it('draws nothing for a range that ends before it begins', () => {
    expect(spread('2026-12-02', '2026-12-01', []).bars).toEqual([]);
  });
});
