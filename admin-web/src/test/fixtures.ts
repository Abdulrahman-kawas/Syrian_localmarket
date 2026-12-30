import type { AdminProvider, Card, CustodyEvent, Overview, Person, Taker, Trace } from '../api/types';

export const LAYLA: Person = { user_id: 'u-layla', name: 'ليلى حداد', phone: '+963900000001' };
export const SAMIA: Person = { user_id: 'u-samia', name: 'سامية خوري', phone: '+963900000002' };
export const RAMI: Person = { user_id: 'u-rami', name: 'رامي ديب', phone: '+963900000007' };
export const YOUSSEF: Person = { user_id: 'u-youssef', name: 'يوسف ديب', phone: '+963900000004' };

const HOME = { id: 'p-home', name: null, kind: 'individual' };
export const BAKERY = { id: 'p-bakery', name: 'فرن القلعة', kind: 'bakery' };

const listing = (over: Partial<Card> = {}): Card => ({
  id: 'l-1',
  offer_type: 'free',
  status: 'sold_out',
  title: 'مجدّرة، صحنين',
  category: 'cooked',
  image: null,
  provider: HOME,
  area: { name_ar: 'باب توما', name_en: 'Bab Touma' },
  governorate: 'SY-DI',
  price: null,
  original_price: null,
  quantity_available: 0,
  quantity_total: 1,
  pickup_start: '2026-12-30T10:00:00Z',
  pickup_end: '2026-12-30T16:00:00Z',
  ...over,
});

let line = 0;
export const event = (name: string, over: Partial<CustodyEvent> = {}): CustodyEvent => {
  line += 1;
  return {
    id: line,
    seq: line,
    event: name,
    listing_id: 'l-1',
    claim_id: null,
    record_no: null,
    actor: LAYLA,
    giver: LAYLA,
    provider: HOME,
    receiver: null,
    quantity: 1,
    method: null,
    strength: null,
    by_delegate: null,
    distance_m: null,
    detail: {},
    occurred_at: '2026-12-30T10:00:00Z',
    recorded_at: '2026-12-30T10:00:01Z',
    ...over,
  };
};

export const taker = (over: Partial<Taker> = {}): Taker => ({
  claim_id: 'c-1',
  record_no: 'DI-ABCD-123',
  person: SAMIA,
  quantity: 1,
  state: 'completed',
  completed_at: '2026-12-30T11:20:00Z',
  method: 'live_type',
  strength: 2,
  ...over,
});

/** ليلى gave to سامية after one wrong tap; رامي had reserved earlier and did not come. */
export const homeTrace = (over: Partial<Trace> = {}): Trace => {
  const samia = { claim_id: 'c-1', record_no: 'DI-ABCD-123', receiver: SAMIA };
  const rami = { claim_id: 'c-0', record_no: 'DI-WXYZ-900', receiver: RAMI };
  return {
    listing: listing(),
    status: 'sold_out',
    pickup: { lat: 33.5138, lng: 36.2985, address_note: 'قدام الصيدلية' },
    chain_valid: true,
    events: [
      event('published'),
      event('claimed', { ...rami, actor: RAMI }),
      event('expired', { ...rami, actor: null, detail: { reason: 'receiver_no_show' } }),
      event('claimed', { ...samia, actor: SAMIA }),
      event('accepted', samia),
      event('proof_failed', { ...samia, method: 'live_tap' }),
      event('handed_over', {
        ...samia,
        method: 'live_type',
        strength: 2,
        distance_m: 12,
        occurred_at: '2026-12-30T11:20:00Z',
      }),
    ],
    takers: [
      taker(),
      taker({
        claim_id: 'c-0',
        record_no: 'DI-WXYZ-900',
        person: RAMI,
        state: 'expired',
        completed_at: null,
        method: null,
        strength: null,
      }),
    ],
    reports: [],
    ...over,
  };
};

export const provider = (over: Partial<AdminProvider> = {}): AdminProvider => ({
  id: BAKERY.id,
  name: BAKERY.name,
  kind: BAKERY.kind,
  governorate: 'SY-HL',
  area: { name_ar: 'حلب', name_en: 'Aleppo' },
  phone: '+963212223333',
  handovers_count: 41,
  member_since: '2026-11-01T08:00:00Z',
  status: 'active',
  owner_id: 'u-owner',
  ...over,
});

export const OVERVIEW: Overview = {
  listings_active: 189,
  claims_open: 7,
  awaiting_now: 2,
  completed_today: 31,
  completed_7d: 204,
  by_method: { qr: 80, live_tap: 60, live_type: 40, pickup_code: 14, attest: 10 },
  attest_unconfirmed: 3,
  disputes_open: 1,
  reports_open: 4,
  listings_frozen: 1,
  jobs_dead: 0,
  worker_last_seen: '2026-12-30T11:59:00Z',
  by_governorate: [{ code: 'SY-DI', active: 17, completed_7d: 50 }],
};
