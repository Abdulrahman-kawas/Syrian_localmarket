import type { Href } from 'expo-router';
import type { Notice } from '@/api/types';
import type { I18n } from '@/i18n';

/** Where a notice leads: the appointment, the conversation, my offer, or my account. */
export function noticeTarget({ type, data }: Pick<Notice, 'type' | 'data'>): Href {
  // Paying for somebody else is on the website only, so far.
  if (type === 'phone_moved' || type === 'paid_shop' || type === 'paid_payer') return '/account';
  if (type === 'verification_result' || type === 'verify_reminder') {
    return data.provider_id
      ? { pathname: '/provider/[id]/verify', params: { id: data.provider_id } }
      : '/verify';
  }
  if (data.conversation_id) return { pathname: '/chat/[id]', params: { id: data.conversation_id } };
  if (data.claim_id) return { pathname: '/claim/[id]', params: { id: data.claim_id } };
  if (data.listing_id) return { pathname: '/offer/[id]', params: { id: data.listing_id } };
  return '/dates';
}

export function noticeText(
  { type, data }: Pick<Notice, 'type' | 'data'>,
  { t, count, language }: I18n,
): string {
  const { title = '', reason = '' } = data;
  if (type === 'verify_reminder') {
    return t(`notice.${type}`, { name: data.name ?? '', left: count('time.daysLeft', data.days_left ?? 1) });
  }
  if (type === 'verification_result') {
    // Without a shop's name it is about the person.
    const name = data.name ?? t('notice.verification_me');
    if (data.move)
      return t(data.state === 'rejected' ? 'notice.move_refused' : 'notice.move_agreed', { name, reason });
    return data.state === 'rejected'
      ? t('notice.verification_refused', { name, reason })
      : t(`notice.${type}`, { name });
  }
  if (type === 'shipping') {
    const company = (language === 'ar' ? data.company_ar : data.company_en) ?? '';
    return t(data.state === 'ask' ? 'notice.shipping_ask' : `notice.${type}`, { title, company });
  }
  const more = (data.count ?? 1) - 1;
  if (type === 'shop_news' && more > 0)
    return t('notice.shop_news_more', { title, name: data.name ?? '', more });
  return t(`notice.${type}`, { title, name: data.name ?? '' });
}

/** The list tells once that someone wrote, with the newest message, however long the conversation went on. */
export function oncePerChat(notices: readonly Notice[]): Notice[] {
  const told = new Set<string>();
  return notices.filter(({ type, data }) => {
    if (type !== 'message_new' || !data.conversation_id) return true;
    if (told.has(data.conversation_id)) return false;
    told.add(data.conversation_id);
    return true;
  });
}
