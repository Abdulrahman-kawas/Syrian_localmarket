import { anchorDirection } from './bidi';
import { damascusDay, daysUntil, pluralForm, toLatinDigits, withDigits } from './format';
import { createI18n } from '.';

const ar = createI18n('ar', 'latn');
const arab = createI18n('ar', 'arab');
const en = createI18n('en', 'latn');
/** Wednesday, 13:10 in Damascus. */
const now = new Date('2026-12-30T10:10:00Z');

describe('numbers', () => {
  it('follow the digits a person chose, and are read from any keyboard', () => {
    expect(arab.digits('4821')).toBe('٤٨٢١');
    expect(toLatinDigits('٤٨٢١ ۴۸۲۱')).toBe('4821 4821');
    expect(withDigits('4821', 'latn')).toBe('4821');
  });
  it('group thousands and drop empty fractions', () => {
    expect(en.number(12500)).toBe('12,500');
    expect(en.price(40)).toContain('40');
    expect(en.price(40.5)).toContain('40.50');
  });
  it('keep the minus and the percent sign on the side where they are read', () => {
    // Without the marks an Arabic line shows 50%- .
    expect(ar.t('offers.discount', { n: 50 })).toBe('\u200e-50\u200e%\u200e');
    expect(en.t('offers.discount', { n: 50 })).toBe('-50%');
  });
  it('take the right Arabic plural', () => {
    const forms = [1, 2, 3, 10, 11, 99, 100, 102, 103, 111].map((n) => pluralForm('ar', n));
    expect(forms).toEqual(['one', 'two', 'few', 'few', 'many', 'many', 'other', 'other', 'few', 'many']);
    expect(pluralForm('en', 2)).toBe('other');
    expect(ar.count('map.offers', 2)).toBe('عرضين');
    expect(arab.count('map.offers', 12)).toBe('١٢ عرض');
  });
  it('round distances the way people say them', () => {
    expect(en.distance(283)).toBe('280 m');
    expect(en.distance(1234)).toBe('1.2 km');
    expect(en.distance(14300)).toBe('14 km');
    expect(en.distance(400, true)).not.toBe(en.distance(400));
  });
});

describe('time, always in Damascus', () => {
  it('knows summer time ended in 2022', () => {
    expect(damascusDay(new Date('2026-07-01T21:30:00Z'))).toBe('2026-07-02');
    expect(damascusDay(new Date('2026-07-01T20:59:00Z'))).toBe('2026-07-01');
  });
  it('counts days on the calendar, not in hours', () => {
    expect(daysUntil('2026-12-31', new Date('2026-12-30T20:59:00Z'))).toBe(1);
    expect(daysUntil('2026-12-31', new Date('2026-12-30T21:01:00Z'))).toBe(0);
  });
  it('names a pickup window, the day only once', () => {
    const range = en.range(new Date('2026-12-30T09:00:00Z'), new Date('2026-12-30T15:00:00Z'), now);
    expect(range).toMatch(/now/i);
    expect(range).toContain('6:00');
    expect(range).not.toMatch(/today/i);
    const later = en.range(new Date('2026-12-30T12:00:00Z'), new Date('2026-12-31T09:00:00Z'), now);
    expect(later).toMatch(/today.*tomorrow/i);
  });
  it('says closed when it is closed', () => {
    expect(en.until(new Date('2026-12-30T10:00:00Z'), now)).toBe(en.t('time.closed'));
  });
});

describe('direction of a line', () => {
  it('marks only lines a phone would guess wrong', () => {
    const line = ar.list(['DI-7K4M-218', 'مجدّرة']);
    expect(anchorDirection(line, 'rtl')).toBe('\u2068DI-7K4M-218\u2069، مجدّرة');
    expect(anchorDirection('4 عروض', 'rtl')).toBe('4 عروض');
    expect(anchorDirection('4821', 'rtl')).toBe('\u200f4821');
    // Written by somebody else, in the other script: its own order, on this side of the screen.
    expect(anchorDirection('خبز العصر.', 'ltr')).toBe('\u200e\u2068خبز العصر.\u2069');
    expect(anchorDirection('', 'rtl')).toBe('');
  });
});

describe('two scripts in one line', () => {
  it('holds a name in the other script together and leaves the rest alone', () => {
    expect(en.list(['Sakbeh', 'فرن الشهباء', '30 left'])).toBe('Sakbeh, \u2068فرن الشهباء\u2069, 30 left');
    expect(ar.list(['سكبة', 'فرن الشهباء', null, 'باقي 30'])).toBe('سكبة، فرن الشهباء، باقي 30');
    expect(en.t('claim.from', { name: 'سامية' })).toBe('From \u2068سامية\u2069');
    expect(ar.t('claim.from', { name: 'سامية' })).toBe('من سامية');
  });
});
