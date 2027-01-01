import type { Card, Claim, Handover, Trust } from '@/api/types';

const id = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, '0')}`;

export const trust = (over: Partial<Trust> = {}): Trust => ({
  verified: false,
  phone_confirmed: true,
  alias: false,
  deals: 12,
  people: 9,
  last_deal: 'week',
  since: '2026-01-01T21:00:00Z',
  badge: 'active',
  ...over,
});

export const card = (over: Partial<Card> = {}): Card => ({
  id: id(1),
  product_id: null,
  offer_type: 'sale',
  status: 'active',
  title: 'خبز تنّور، ربطة',
  category: 'bread',
  image: null,
  provider: { id: id(2), name: 'فرن الأمل', kind: 'bakery', verified: true, deals: 12 },
  area: { name_ar: 'باب توما', name_en: 'Bab Touma, Damascus' },
  governorate: 'SY-DI',
  price: '40.00',
  original_price: '80.00',
  discount_percent: 50,
  currency: 'SYP',
  unit_label: 'ربطة',
  quantity_available: 4,
  quantity_total: 4,
  feeds_people: null,
  expiry_date: null,
  expiry_class: null,
  pickup_start: '2026-05-10T12:00:00Z',
  pickup_end: '2026-05-10T18:00:00Z',
  distance_m: 280,
  location_exact: true,
  within_radius: true,
  paid_forward: false,
  ...over,
});

export const handover = (over: Partial<Handover> = {}): Handover => ({
  method: 'live_tap',
  strength: 2,
  by_delegate: false,
  occurred_at: '2026-05-10T14:40:00Z',
  completed_at: '2026-05-10T14:40:01Z',
  confirmed_at: null,
  disputed_at: null,
  needs_my_confirmation: false,
  confirm_by: null,
  handed_by_name: 'ليلى',
  ...over,
});

/** A household's plate of food: no name, no exact place. */
export const freeCard = (over: Partial<Card> = {}): Card =>
  card({
    offer_type: 'free',
    title: 'مجدّرة',
    category: 'cooked',
    provider: { id: id(3), name: null, kind: 'individual', verified: false, deals: 0 },
    price: null,
    original_price: null,
    discount_percent: null,
    unit_label: null,
    location_exact: false,
    ...over,
  });

export const claim = (over: Partial<Claim> = {}): Claim => ({
  id: id(10),
  record_no: 'DI-7K4M-218',
  role: 'receiver',
  state: 'reserved',
  end_reason: null,
  quantity: 1,
  is_free: true,
  total_price: null,
  created_at: '2026-05-10T14:00:00Z',
  accept_by: null,
  accepted_at: '2026-05-10T14:02:00Z',
  hold_expires_at: '2026-05-10T15:02:00Z',
  server_time: '2026-05-10T14:03:00Z',
  listing: freeCard(),
  provider: { id: id(3), name: null, kind: 'individual' },
  counterparty: {
    first_name: 'ليلى',
    completed_count: 3,
    phone: null,
    trust: trust(),
    no_shows_90d: null,
  },
  my_phone_shared: false,
  pickup: null,
  proof_kit: null,
  proof: { tap_allowed: true, type_attempts_left: 5, code_attempts_left: 5, code_locked_until: null },
  handover: null,
  conversation_id: null,
  can_report_until: null,
  ...over,
});
