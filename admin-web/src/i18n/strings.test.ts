import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { ApiError } from '../api/client';
import { GOVERNORATES } from '../governorates';
import { ar } from './ar';
import { createI18n, type StringKey } from './create';
import { en } from './en';

const keys = Object.keys(ar) as StringKey[];
const holes = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map(([, name]) => name).sort();

describe('strings', () => {
  it('has the same entries in both languages', () => {
    expect(Object.keys(en).sort()).toEqual([...keys].sort());
  });
  it.each(keys)('%s is filled in and takes the same values', (key) => {
    expect(ar[key].trim()).not.toBe('');
    expect(en[key].trim()).not.toBe('');
    expect(holes(en[key])).toEqual(holes(ar[key]));
  });
  it('fills values in and groups digits', () => {
    expect(createI18n('en').t('trace.takers', { n: 1200 })).toContain('(1,200)');
  });
  it('shows Damascus time whatever the clock of this computer says', () => {
    expect(createI18n('en').time('2026-12-30T11:20:00Z')).toBe('30/12/2026, 14:20');
    expect(createI18n('ar').time(null)).toBe(ar['common.none']);
  });
  it('names an error by its code, and an unknown one with its code', () => {
    const { error } = createI18n('en');
    expect(error(new ApiError(0, 'OFFLINE', ''))).toBe(en['error.OFFLINE']);
    expect(error(new ApiError(418, 'TEAPOT', ''))).toContain('TEAPOT');
  });
});

/** The API's own lists. A value without words would reach the admin as English code. */
describe('words for what the API sends', () => {
  const source = readFileSync(resolve('../backend/app/reference.py'), 'utf8');
  const list = (name: string) => {
    const block = new RegExp(`^${name} = Literal\\[([^\\]]+)\\]`, 'm').exec(source);
    if (!block) throw new Error(`reference.py has no ${name}`);
    return [...block[1].matchAll(/"([^"]+)"/g)].map(([, value]) => value);
  };
  it.each([
    ['CustodyEventName', 'event'],
    ['EndReason', 'reason'],
    ['ClaimState', 'claimState'],
    ['ListingStatus', 'listingStatus'],
    ['ProofMethod', 'method'],
    ['ReportKind', 'report'],
    ['ReportStatus', 'reportStatus'],
    ['ProviderKind', 'kind'],
    ['OfferType', 'offer'],
    ['CategorySlug', 'category'],
    ['VerificationState', 'check'],
    ['NameState', 'nameState'],
    ['ExportGroup', 'group'],
    ['InvoiceType', 'document'],
    ['VoidReason', 'void'],
  ])('%s', (name, group) => {
    const missing = list(name).filter((value) => !(`${group}.${value}` in ar));
    expect(missing).toEqual([]);
  });
  it('has the same governorates as the API and the same names as the phone app', () => {
    expect(GOVERNORATES.map(({ code }) => code)).toEqual(list('GovernorateCode'));
    const phone = readFileSync(resolve('../mobile/src/theme/governorates.ts'), 'utf8');
    const names = [...phone.matchAll(/code: '(SY-..)',\s+name: \{ ar: '([^']+)', en: '([^']+)' \}/g)];
    expect(GOVERNORATES.map(({ code, ar: a, en: e }) => [code, a, e])).toEqual(
      names.map(([, ...parts]) => parts),
    );
  });
});
