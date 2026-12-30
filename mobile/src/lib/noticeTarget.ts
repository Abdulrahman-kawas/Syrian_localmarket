import type { Href } from 'expo-router';
import type { Notice } from '@/api/types';

/** Where a notice leads: the appointment, the conversation, my offer, or my account. */
export function noticeTarget({ type, data }: Pick<Notice, 'type' | 'data'>): Href {
  if (type === 'phone_moved') return '/account';
  if (data.conversation_id) return { pathname: '/chat/[id]', params: { id: data.conversation_id } };
  if (data.claim_id) return { pathname: '/claim/[id]', params: { id: data.claim_id } };
  if (data.listing_id) return { pathname: '/offer/[id]', params: { id: data.listing_id } };
  return '/dates';
}
