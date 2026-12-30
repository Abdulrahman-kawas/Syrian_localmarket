import { readdirSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { ApiError } from '@/api/client';
import { CATEGORIES, CLAIM_REPORT_KINDS, CONTAINS, LISTING_REPORT_KINDS, PROVIDER_KINDS } from '@/api/types';
import { ar } from './ar';
import { en } from './en';
import { errorText } from './errors';
import { createI18n } from '.';

type Entry = string | Partial<Record<string, string>>;
const tables: Record<string, Record<string, Entry>> = { ar, en };
const keys = Object.keys(ar);
const holes = (text = '') => [...text.matchAll(/\{(\w+)\}/g)].map(([, name]) => name).sort();
const longest = (entry: Entry) => (typeof entry === 'string' ? entry : entry.other);

describe('the two languages', () => {
  it('have the same entries', () => {
    expect(Object.keys(en).sort()).toEqual([...keys].sort());
  });
  it('take the same values and leave nothing empty', () => {
    const faults = keys.filter((key) => {
      const [a, e] = [tables.ar[key], tables.en[key]];
      const texts = [a, e].flatMap((entry) => (typeof entry === 'string' ? [entry] : Object.values(entry)));
      return (
        typeof a !== typeof e ||
        texts.some((text) => !text?.trim()) ||
        holes(longest(a)).join() !== holes(longest(e)).join()
      );
    });
    expect(faults).toEqual([]);
  });
  it('have every plural Arabic needs, and the number wherever it is not a word of its own', () => {
    const plurals = Object.entries(tables.ar).filter(([, entry]) => typeof entry !== 'string');
    expect(plurals.length).toBeGreaterThan(5);
    for (const [key, entry] of plurals) {
      const forms = entry as Record<string, string>;
      expect([key, Object.keys(forms).sort()]).toEqual([key, ['few', 'many', 'one', 'other', 'two']]);
      for (const form of ['few', 'many', 'other']) expect(forms[form]).toContain('{n}');
    }
  });
  it('contain no entry that nothing uses', () => {
    const files = (dir: string): string[] =>
      readdirSync(dir, { withFileTypes: true }).flatMap((item) =>
        item.isDirectory()
          ? files(join(dir, item.name))
          : /\.tsx?$/.test(item.name) && !/\.test\.|worker\.gen|^(ar|en)\.ts$/.test(item.name)
            ? [join(dir, item.name)]
            : [],
      );
    const source = files(resolve(__dirname, '..'))
      .map((file) => readFileSync(file, 'utf8'))
      .join('\n');
    // Keys put together from a value, such as t(`kind.${kind}`), count by their first part.
    const built = [...source.matchAll(/`([\w.]+\.)\$\{/g)].map(([, prefix]) => prefix);
    const unused = keys.filter(
      (key) =>
        !source.includes(`'${key}'`) &&
        !source.includes(`"${key}"`) &&
        !built.some((prefix) => key.startsWith(prefix)),
    );
    expect(unused).toEqual([]);
  });
});

describe('words for what the API sends', () => {
  const reference = readFileSync(resolve(__dirname, '../../../backend/app/reference.py'), 'utf8');
  const list = (name: string) => {
    const block = new RegExp(`^${name} = Literal\\[([^\\]]+)\\]`, 'm').exec(reference);
    if (!block) throw new Error(`reference.py has no ${name}`);
    return [...block[1].matchAll(/"([^"]+)"/g)].map(([, value]) => value);
  };
  const without = (values: readonly string[], prefix: string) =>
    values.filter((value) => !(`${prefix}.${value}` in ar));

  it('knows the same lists as the server', () => {
    expect([...PROVIDER_KINDS]).toEqual(list('ProviderKind'));
    expect([...CATEGORIES]).toEqual(list('CategorySlug'));
    expect([...CONTAINS]).toEqual(list('Contains'));
    const reports = list('ReportKind');
    expect([...CLAIM_REPORT_KINDS, ...LISTING_REPORT_KINDS].filter((k) => !reports.includes(k))).toEqual([]);
  });
  it.each([
    ['ProviderKind', 'kind'],
    ['NoticeType', 'notice'],
    ['ProofMethod', 'proof'],
    ['ListingStatus', 'status'],
    ['EndReason', 'end'],
  ])('has words for every %s', (name, prefix) => {
    expect(without(list(name), prefix)).toEqual([]);
  });
  it('has a sentence for every refusal, with every value filled in', () => {
    const errors = readFileSync(resolve(__dirname, '../../../backend/app/core/errors.py'), 'utf8');
    const codes = [...errors.matchAll(/^ {4}"([A-Z_]+)": \d+,/gm)].map(([, code]) => code);
    expect(codes.length).toBeGreaterThan(40);
    expect(without(codes, 'error')).toEqual([]);
  });
});

describe('errors in words', () => {
  const now = new Date('2026-12-30T10:00:00Z');
  const say = (code: string, details = {}, language: 'ar' | 'en' = 'en') =>
    errorText(createI18n(language, 'latn'), new ApiError(409, code, 'server text', details), now);
  it('names times in Damascus and numbers from the answer', () => {
    expect(say('NOT_ENOUGH_LEFT', { available: 2 })).toContain('2');
    expect(say('FREE_COOLDOWN', { available_at: '2026-12-30T12:30:00Z' })).toContain('3:30');
  });
  it('says which rule an alias broke, and names the day when a new one is possible', () => {
    expect(say('ALIAS_NOT_ALLOWED', { reason: 'digits' })).toBe(en['error.ALIAS_NOT_ALLOWED.digits']);
    expect(say('ALIAS_NOT_ALLOWED', { reason: 'something new' })).toBe(en['error.ALIAS_NOT_ALLOWED']);
    expect(say('ALIAS_TOO_SOON', { until: '2027-01-29T22:30:00Z' })).toContain('30/1/2027');
  });
  it('never shows the server’s own text or an empty place', () => {
    for (const code of Object.keys(ar).filter((key) => key.startsWith('error.'))) {
      expect(say(code.slice(6))).not.toContain('server text');
    }
    expect(say('SOMETHING_NEW')).toBe(en['error.UNKNOWN']);
    expect(errorText(createI18n('en', 'latn'), new Error('boom'))).toBe(en['error.UNKNOWN']);
  });
});
