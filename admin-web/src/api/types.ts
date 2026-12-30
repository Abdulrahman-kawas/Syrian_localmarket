/** docs/CONTRACT.md, the parts the admin reads. Every field is always present. */
export type Ts = string;
export type Uuid = string;
export type Money = string;

export interface Page<T> {
  items: T[];
  next_cursor: string | null;
  has_more: boolean;
}

export const LISTING_STATUSES = [
  'active',
  'reserved',
  'sold_out',
  'paused',
  'expired',
  'frozen',
  'hidden',
  'withdrawn',
] as const;
export type ListingStatus = (typeof LISTING_STATUSES)[number];
export type ClaimState = 'awaiting_giver' | 'reserved' | 'completed' | 'cancelled' | 'expired';
export const PROOF_METHODS = ['qr', 'live_tap', 'live_type', 'pickup_code', 'attest', 'legacy'] as const;
export type ProofMethod = (typeof PROOF_METHODS)[number];
export type ProviderKind = string;
export const REPORT_KINDS = [
  'ill',
  'smell',
  'mould',
  'not_as_described',
  'not_food',
  'wrong_person',
  'behaviour',
  'other',
  'disputed_handover',
  'giver_absent_repeat',
  'late_proof_conflict',
] as const;
export type ReportKind = (typeof REPORT_KINDS)[number];
export const REPORT_STATUSES = ['open', 'reviewing', 'resolved', 'dismissed'] as const;
export type ReportStatus = (typeof REPORT_STATUSES)[number];
export type AccountStatus = 'active' | 'suspended';

export interface Image {
  id: Uuid;
  w240: string;
  w640: string;
  w1280: string;
  width: number;
  height: number;
  color: string;
}
export interface Card {
  id: Uuid;
  offer_type: 'sale' | 'free';
  status: ListingStatus;
  title: string;
  category: string;
  image: Image | null;
  provider: { id: Uuid; name: string | null; kind: ProviderKind };
  area: { name_ar: string; name_en: string };
  governorate: string;
  price: Money | null;
  original_price: Money | null;
  quantity_available: number;
  quantity_total: number;
  pickup_start: Ts;
  pickup_end: Ts;
}
export interface OwnerCard extends Card {
  quantity_reserved: number;
  quantity_handed: number;
  live_claims: number;
}

export interface Me {
  id: Uuid;
  first_name: string;
  last_name: string;
  role: 'user' | 'admin';
}
export interface Tokens {
  access_token: string;
  expires_in: number;
  refresh_token: string;
  user: Me;
}

export interface AdminUser {
  id: Uuid;
  first_name: string;
  last_name: string;
  phone: string | null;
  phone_verified: boolean;
  email: string | null;
  governorate: string | null;
  role: 'user' | 'admin';
  suspended: boolean;
  created_at: Ts;
}
export interface AdminUserDetail extends AdminUser {
  providers: { id: Uuid; name: string | null; kind: ProviderKind; role: 'owner' | 'staff' }[];
  no_shows_30d: number;
  completed_pickups: number;
  completed_handovers: number;
  reports_against: number;
  reports_by: number;
}
export interface AdminProvider {
  id: Uuid;
  name: string | null;
  kind: ProviderKind;
  governorate: string;
  area: { name_ar: string; name_en: string };
  phone: string | null;
  handovers_count: number;
  member_since: Ts;
  status: AccountStatus;
  owner_id: Uuid;
}
export interface AdminReport {
  id: Uuid;
  kind: ReportKind;
  status: ReportStatus;
  note: string | null;
  images: Image[];
  reporter: AdminUser | null;
  claim_id: Uuid | null;
  record_no: string | null;
  listing_id: Uuid | null;
  listing_title: string | null;
  admin_note: string | null;
  created_at: Ts;
  updated_at: Ts;
}

export interface Person {
  user_id: Uuid | null;
  name: string;
  phone: string | null;
}
export interface CustodyEvent {
  id: number;
  seq: number;
  event: string;
  listing_id: Uuid;
  claim_id: Uuid | null;
  record_no: string | null;
  actor: Person | null;
  giver: Person | null;
  provider: { id: Uuid; name: string | null; kind: ProviderKind };
  receiver: Person | null;
  quantity: number | null;
  method: ProofMethod | null;
  strength: number | null;
  by_delegate: boolean | null;
  distance_m: number | null;
  detail: Record<string, unknown>;
  occurred_at: Ts;
  recorded_at: Ts;
}
export interface Taker {
  claim_id: Uuid;
  record_no: string;
  person: Person;
  quantity: number;
  state: ClaimState;
  completed_at: Ts | null;
  method: ProofMethod | null;
  strength: number | null;
}
export interface Trace {
  listing: Card;
  status: ListingStatus;
  pickup: { lat: number; lng: number; address_note: string | null };
  chain_valid: boolean;
  events: CustodyEvent[];
  takers: Taker[];
  reports: AdminReport[];
}

export interface Overview {
  listings_active: number;
  claims_open: number;
  awaiting_now: number;
  completed_today: number;
  completed_7d: number;
  by_method: Record<'qr' | 'live_tap' | 'live_type' | 'pickup_code' | 'attest', number>;
  attest_unconfirmed: number;
  disputes_open: number;
  reports_open: number;
  listings_frozen: number;
  jobs_dead: number;
  worker_last_seen: Ts | null;
  by_governorate: { code: string; active: number; completed_7d: number }[];
}
export type HitType = 'claim' | 'listing' | 'user' | 'provider';
export interface SearchHit {
  type: HitType;
  id: Uuid;
  title: string;
  subtitle: string;
}
export interface Job {
  id: number;
  kind: string;
  run_at: Ts;
  attempts: number;
  last_error: string | null;
}
export interface AuditRow {
  id: string;
  admin_name: string;
  action: string;
  target_type: string;
  target_id: string | null;
  note: string | null;
  created_at: Ts;
}
