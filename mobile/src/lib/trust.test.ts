import type { Provider, Verification } from '@/api/types';
import { createI18n } from '@/i18n';
import { trust } from '@/test/fixtures';
import { lastRequest, standingOf } from './standing';
import { trustWords } from './trust';

const ar = createI18n('ar', 'latn');
const en = createI18n('en', 'latn');

describe('what stands beside a name', () => {
  it('says how many dealings and with how many people, in both languages', () => {
    expect(trustWords(trust(), ar).numbers).toBe('12 تعامل مع 9 أشخاص');
    expect(trustWords(trust(), en).numbers).toBe('12 deals with 9 people');
    expect(trustWords(trust({ deals: 1, people: 1 }), ar).numbers).toBe('تعامل واحد مع شخص واحد');
    expect(trustWords(trust({ deals: 100, people: 2 }), ar).numbers).toBe('100 تعامل مع شخصين');
  });
  it('has a word for each mark, and never calls a phone number "verified"', () => {
    expect(trustWords(trust({ verified: true }), ar)).toMatchObject({ mark: 'verified', label: 'موثّق' });
    expect(trustWords(trust(), ar)).toMatchObject({ mark: 'phone', label: 'الرقم مؤكد' });
    expect(trustWords(trust({ phone_confirmed: false }), ar)).toMatchObject({ mark: null, label: null });
  });
  it('calls a newcomer new and nothing else', () => {
    const words = trustWords(trust({ deals: 0, people: 0, last_deal: null, badge: 'new' }), ar);
    expect(words.numbers).toBe('جديد');
  });
  it('tells that a name is an alias', () => {
    expect(trustWords(trust({ alias: true }), ar).alias).toBe('اسم مستعار');
    expect(trustWords(trust(), ar).alias).toBeNull();
  });
});

describe('a shop and its deadline', () => {
  const now = new Date('2027-01-10T09:00:00Z');
  const shop = (over: Partial<Pick<Provider, 'verify_by' | 'verify_pending'>>, verified = false) =>
    standingOf({ trust: trust({ verified }), verify_by: null, verify_pending: false, ...over }, now);
  it('counts whole days, and the last one is a day', () => {
    expect(shop({ verify_by: '2027-01-17T09:00:00Z' })).toEqual({ state: 'open', daysLeft: 7 });
    expect(shop({ verify_by: '2027-01-10T09:00:01Z' })).toEqual({ state: 'open', daysLeft: 1 });
  });
  it('stops at the deadline, unless a request waits or the mark is there', () => {
    const past = { verify_by: '2027-01-10T09:00:00Z' };
    expect(shop(past)).toEqual({ state: 'stopped' });
    expect(shop({ ...past, verify_pending: true })).toEqual({ state: 'pending' });
    expect(shop(past, true)).toEqual({ state: 'verified' });
  });
  it('says nothing about days where there is no deadline', () => {
    expect(shop({})).toEqual({ state: 'open', daysLeft: null });
  });
  it('finds the newest request of the shop, and the person’s own apart from it', () => {
    const request = (id: string, provider_id: string | null) => ({ id, provider_id }) as Verification;
    const list = [request('3', 'b'), request('2', null), request('1', 'b')];
    expect(lastRequest(list, 'b')?.id).toBe('3');
    expect(lastRequest(list, null)?.id).toBe('2');
    expect(lastRequest(list, 'a')).toBeNull();
    expect(lastRequest(undefined, null)).toBeNull();
  });
});
