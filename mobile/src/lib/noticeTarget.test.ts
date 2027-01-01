import type { Notice } from '@/api/types';
import { createI18n } from '@/i18n';
import { noticeTarget, noticeText, oncePerChat } from './noticeTarget';

const ar = createI18n('ar', 'latn');
const text = (type: Notice['type'], data: Notice['data']) => noticeText({ type, data }, ar);

describe('notices about being checked', () => {
  it('say what was decided, about whom, and why not', () => {
    expect(text('verification_result', { name: 'فرن الشهباء', state: 'verified' })).toBe(
      'تم التوثيق: فرن الشهباء',
    );
    expect(
      text('verification_result', { name: 'فرن الشهباء', state: 'rejected', reason: 'الصورة مو واضحة' }),
    ).toContain('الصورة مو واضحة');
    expect(text('verification_result', { state: 'verified' })).toBe('تم التوثيق: حسابي');
    expect(text('verification_result', { name: 'فرن الشهباء', state: 'verified', move: true })).toContain(
      'بمكانه الجديد',
    );
    expect(
      text('verification_result', {
        name: 'فرن الشهباء',
        state: 'rejected',
        move: true,
        reason: 'ما لقيناه',
      }),
    ).toBe('فرن الشهباء ضل محله وموثّق متل ما هو: ما لقيناه');
  });
  it('count the days that are left', () => {
    expect(text('verify_reminder', { name: 'فرن الشهباء', days_left: 7 })).toContain('باقي 7 أيام');
    expect(text('verify_reminder', { name: 'فرن الشهباء', days_left: 1 })).toContain('باقي يوم واحد');
  });
  it('lead to the shop, or to my own request', () => {
    expect(noticeTarget({ type: 'verify_reminder', data: { provider_id: 'p' } })).toEqual({
      pathname: '/provider/[id]/verify',
      params: { id: 'p' },
    });
    expect(noticeTarget({ type: 'verification_result', data: {} })).toBe('/verify');
  });
});

it('a shop I follow puts something up: what, where, and how many more', () => {
  const data = { provider_id: 'p', listing_id: 'o', name: 'فرن الشهباء', title: 'كعك' };
  expect(text('shop_news', { ...data, count: 1 })).toBe('جديد بـفرن الشهباء: كعك');
  expect(text('shop_news', { ...data, count: 3 })).toBe('جديد بـفرن الشهباء: كعك، ومعه 2 كمان');
  expect(noticeTarget({ type: 'shop_news', data })).toEqual({ pathname: '/offer/[id]', params: { id: 'o' } });
});

it('one conversation is told once, whatever else happened between', () => {
  const notice = (id: string, type: Notice['type'], chat?: string): Notice => ({
    id,
    type,
    data: chat ? { conversation_id: chat } : {},
    read: false,
    created_at: '2027-01-01T00:00:00Z',
  });
  const list = [
    notice('5', 'message_new', 'a'),
    notice('4', 'claim_new'),
    notice('3', 'message_new', 'b'),
    notice('2', 'message_new', 'a'),
  ];
  expect(oncePerChat(list).map(({ id }) => id)).toEqual(['5', '4', '3']);
});

it('names the shipping company in the language of the app', () => {
  const data = { claim_id: 'c', title: 'برغل', company_ar: 'شركة التجربة', company_en: 'Example Shipping' };
  expect(text('shipping', { ...data, state: 'sent' })).toBe('في جديد بالشحن مع شركة التجربة: برغل');
  expect(text('shipping', { ...data, state: 'ask' })).toBe('صار له أسبوع مع شركة التجربة. وصلك؟ برغل');
  expect(noticeTarget({ type: 'shipping', data })).toEqual({ pathname: '/claim/[id]', params: { id: 'c' } });
});
