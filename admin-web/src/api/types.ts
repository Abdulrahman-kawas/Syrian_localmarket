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
  'fake_business',
  'complaint',
  'idea',
] as const;
export type ReportKind = (typeof REPORT_KINDS)[number];
export const REPORT_STATUSES = ['open', 'reviewing', 'resolved', 'dismissed'] as const;
export type ReportStatus = (typeof REPORT_STATUSES)[number];
export const CHECK_STATES = ['pending', 'verified', 'rejected'] as const;
export type CheckState = (typeof CHECK_STATES)[number];
export const NAME_STATES = ['new', 'linked', 'ignored'] as const;
export type NameState = (typeof NAME_STATES)[number];
export const CATEGORIES = [
  'bread',
  'vegetables',
  'fruit',
  'cooked',
  'sweets',
  'dairy_eggs',
  'meat',
  'fish',
  'pantry',
  'packaged',
  'frozen',
  'drinks',
  'snacks',
  'mixed_box',
  'other_food',
] as const;
export type Category = (typeof CATEGORIES)[number];
export const EXPORT_GROUPS = ['product', 'category', 'area', 'day'] as const;
export type ExportGroup = (typeof EXPORT_GROUPS)[number];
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
  /** What everybody else sees instead of the name. */
  alias: string | null;
  verified: boolean;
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
  trust: { verified: boolean };
  verify_by: Ts | null;
  verify_pending: boolean | null;
  status: AccountStatus;
  owner_id: Uuid;
}
export interface InvoicePull {
  side: 'buyer' | 'seller';
  name: string;
  lang: 'ar' | 'en';
  at: Ts;
}
/** The fields of section 27 that this page shows. */
export interface Invoice {
  id: Uuid;
  document: 'invoice' | 'receipt';
  number: string;
  claim_id: Uuid | null;
  paid_id: Uuid | null;
  seller: { id: Uuid; kind: ProviderKind; name: string };
  buyer_name: string;
  title: string;
  total: Money;
  issued_at: Ts;
  voided_at: Ts | null;
  void_reason: 'disputed' | 'returned' | null;
  code: string;
  pulls_count: number;
  pulls: InvoicePull[];
}

export interface Point {
  lat: number;
  lng: number;
}
export interface Address {
  quarter: string | null;
  street: string | null;
  building: string | null;
  floor: string | null;
  landmark: string | null;
}
/** A checked shop was moved by more than 100 metres. Its old point stays public until somebody agrees. */
export interface Move {
  from: Point;
  to: Point;
  distance_m: number;
  address: Address | null;
}
export interface Check {
  id: Uuid;
  provider_id: Uuid | null;
  state: CheckState;
  reason: string | null;
  submitted_at: Ts;
  decided_at: Ts | null;
  /** null: a person asks for themselves. */
  provider: AdminProvider | null;
  user: AdminUser;
  register_no: string | null;
  note: string | null;
  images: Image[];
  /** null: an ordinary request. */
  move: Move | null;
}

export interface Product {
  id: Uuid;
  name_ar: string;
  name_en: string;
  category: Category;
  unit_label: string | null;
}
export type ProductInput = Omit<Product, 'id'>;
/** A shipping company (contract, section 31). */
export interface CarrierInput {
  name_ar: string;
  name_en: string;
  phone: string | null;
  governorates: string[];
  days: number;
  to_door: boolean;
  collects: boolean;
  cold: boolean;
  fee_same: string | null;
  fee_other: string | null;
  is_on: boolean;
}
export interface Carrier extends CarrierInput {
  id: Uuid;
  offers: number;
  on_the_way: number;
}
export interface ProductName {
  id: Uuid;
  text: string;
  category: Category;
  uses: number;
  givers: number;
  first_seen: Ts;
  last_seen: Ts;
  state: NameState;
  product: Product | null;
  similar: Product[];
}

export interface Insights {
  /** Offers that ended in the range. */
  rows: number;
  products: {
    product: Product | null;
    category: Category;
    offers: number;
    handovers: number;
    quantity: number;
    handed: number;
    average_price: Money | null;
    average_discount: number | null;
  }[];
  unmet_searches: { words: string; governorate: string | null; asked: number; unmet: number }[];
  by_day: { day: string; offers: number; free_offers: number; quantity: number; handed: number }[];
  by_area: {
    governorate: string;
    area: { name_ar: string; name_en: string };
    offers: number;
    quantity: number;
    handed: number;
  }[];
  by_hour: { hour: number; offers: number; handovers: number }[];
}
export interface AdminReport {
  id: Uuid;
  kind: ReportKind;
  status: ReportStatus;
  note: string | null;
  contact: string | null;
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
  alias: string | null;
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
  verifications_pending: number;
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
