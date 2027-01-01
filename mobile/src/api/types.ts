/** The API contract (docs/CONTRACT.md, sections 2 to 10) as types. Every response field is always present. */
import type { GovernorateCode } from '@/theme/governorates';

export type Money = string;
export type Ts = string;
export type Uuid = string;

export type OfferType = 'sale' | 'free';
export type ListingStatus =
  'active' | 'reserved' | 'sold_out' | 'paused' | 'expired' | 'frozen' | 'hidden' | 'withdrawn';
export type ClaimState = 'awaiting_giver' | 'reserved' | 'completed' | 'cancelled' | 'expired';
export type EndReason =
  | 'receiver_cancelled'
  | 'giver_cancelled'
  | 'giver_declined'
  | 'giver_silent'
  | 'receiver_no_show'
  | 'giver_absent'
  | 'listing_withdrawn'
  | 'safety_freeze'
  | 'admin_cancelled'
  | 'displaced_by_proof'
  | 'not_sent'
  | 'returned';
export type ProofMethod = 'qr' | 'live_tap' | 'live_type' | 'pickup_code' | 'attest' | 'legacy';
export type PickupPlace = 'premises' | 'door' | 'landmark' | 'third';
export type ExpiryClass = 'best_before' | 'use_by';
export type SyncResult = 'completed' | 'already_completed' | 'downgraded' | 'conflict' | 'rejected';
export type TilesState = 'receiver_absent' | 'syncing' | 'ready' | 'disabled';
export type Role = 'receiver' | 'giver';
export type MemberRole = 'owner' | 'staff';

export const PROVIDER_KINDS = [
  'individual',
  'restaurant',
  'cafe',
  'bakery',
  'sweets',
  'grocery',
  'supermarket',
  'butcher',
  'produce',
  'wholesaler',
  'warehouse',
  'factory',
  'farm',
  'company',
  'hotel',
  'event_hall',
  'charity',
  'other',
] as const;
export type ProviderKind = (typeof PROVIDER_KINDS)[number];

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

export const CONTAINS = [
  'gluten',
  'milk',
  'egg',
  'nuts',
  'peanut',
  'sesame',
  'soy',
  'fish',
  'shellfish',
  'meat',
] as const;
export type Contains = (typeof CONTAINS)[number];

export const CLAIM_REPORT_KINDS = [
  'ill',
  'smell',
  'mould',
  'not_as_described',
  'wrong_person',
  'behaviour',
  'other',
] as const;
export type ClaimReportKind = (typeof CLAIM_REPORT_KINDS)[number];
export const LISTING_REPORT_KINDS = [
  'not_food',
  'not_as_described',
  'fake_business',
  'behaviour',
  'other',
] as const;
export type ListingReportKind = (typeof LISTING_REPORT_KINDS)[number];

export const NOTICE_TYPES = [
  'claim_new',
  'claim_awaiting',
  'claim_accepted',
  'claim_declined',
  'claim_lapsed',
  'claim_cancelled',
  'claim_expired',
  'handover_done',
  'attest_needs_confirm',
  'handover_disputed',
  'giver_absent',
  'listing_paused',
  'listing_frozen',
  'food_hold',
  'food_warning',
  'food_clear',
  'phone_moved',
  'message_new',
  'verification_result',
  'verify_reminder',
  'paid_shop',
  'paid_payer',
  'wait_new',
  'turn_ready',
  'turn_over',
  'shop_news',
  'shipping',
] as const;
export type NoticeType = (typeof NOTICE_TYPES)[number];

export interface Page<T> {
  items: T[];
  next_cursor: string | null;
  has_more: boolean;
}
export interface Point {
  lat: number;
  lng: number;
}
export interface Image {
  id: Uuid;
  w240: string;
  w640: string;
  w1280: string;
  width: number;
  height: number;
  color: string;
}
export interface Area {
  name_ar: string;
  name_en: string;
}

/** What may be known about somebody before dealing with them. `deals` and `people` of a giver count only gifts and sales. */
export interface Trust {
  verified: boolean;
  phone_confirmed: boolean;
  /** The name shown is not the real one. */
  alias: boolean;
  deals: number;
  people: number;
  last_deal: 'week' | 'month' | 'older' | null;
  since: Ts;
  badge: 'new' | 'active' | 'trusted';
}
export interface Product {
  id: Uuid;
  name_ar: string;
  name_en: string;
  category: Category;
  unit_label: string | null;
}

export interface Card {
  id: Uuid;
  offer_type: OfferType;
  status: ListingStatus;
  title: string;
  category: Category;
  image: Image | null;
  product_id: Uuid | null;
  provider: { id: Uuid; name: string | null; kind: ProviderKind; verified: boolean; deals: number };
  area: Area;
  governorate: GovernorateCode;
  /** Of a shop. A home's comes with the reservation. */
  street?: string | null;
  price: Money | null;
  original_price: Money | null;
  discount_percent: number | null;
  currency: 'SYP';
  unit_label: string | null;
  quantity_available: number;
  quantity_total: number;
  feeds_people: number | null;
  expiry_date: string | null;
  expiry_class: ExpiryClass | null;
  pickup_start: Ts;
  pickup_end: Ts;
  distance_m: number | null;
  location_exact: boolean;
  within_radius: boolean | null;
  /** Somebody else has paid for it: a gift with a price behind it (section 23). */
  paid_forward: boolean;
}
/** The parts of an address. A home's are as private as its exact point. */
export interface Address {
  quarter: string | null;
  street: string | null;
  building: string | null;
  floor: string | null;
  landmark: string | null;
}
/** A shop as it stands on the map, with or without an offer today. */
export interface ShopPin extends Point {
  id: Uuid;
  name: string;
  kind: ProviderKind;
  verified: boolean;
  address: Address | null;
  /** null: only members see it. */
  live_offers: number | null;
}
export interface StreetNear {
  name_ar: string;
  name_en: string | null;
  distance_m: number;
}
/** What lies under a point: its streets, nearest first, and the shops around it. */
export interface GeoAddress {
  supported: boolean;
  governorate: GovernorateCode | null;
  place: Area | null;
  quarter: string | null;
  streets: StreetNear[];
  near: { id: Uuid; name: string; kind: ProviderKind; distance_m: number }[];
}
export interface GeoHit extends Point {
  type: 'place' | 'street' | 'shop';
  id: string;
  name_ar: string;
  name_en: string | null;
  area: Area;
  governorate: GovernorateCode;
}
export interface Listing extends Card {
  trust: Trust;
  description: string | null;
  storage_note: string | null;
  contains: Contains[];
  cooked_at: Ts | null;
  images: Image[];
  location: Point & { exact: boolean };
  pickup_place: PickupPlace;
  /** null: this offer's address is not for this reader, or was typed as one line before. */
  address: Address | null;
  address_note: string | null;
  phone: string | null;
  hold_minutes: number | null;
  max_per_person: number | null;
  created_at: Ts;
  is_mine: boolean;
  auto_accept: boolean;
  my_claim: { id: Uuid; state: ClaimState } | null;
  claim_block: { code: string; until: Ts | null } | null;
  /** Who waits for an offer that is reserved (section 24). Null while nobody has to wait. */
  line?: { waiting: number; place: number | null; until: Ts | null; can_join: boolean } | null;
}
export interface OwnerCard extends Card {
  quantity_reserved: number;
  quantity_handed: number;
  live_claims: number;
  /** In line for it (section 24). */
  waiting?: number;
}
export interface FeedPage extends Page<Card> {
  summary: { count: number; capped: boolean; closing_soon: number } | null;
}

export interface Provider {
  id: Uuid;
  name: string | null;
  kind: ProviderKind;
  governorate: GovernorateCode;
  area: Area;
  address: Address | null;
  address_note: string | null;
  photo: Image | null;
  phone: string | null;
  phone_public: boolean;
  handovers_count: number;
  member_since: Ts;
  location: Point & { exact: boolean };
  my_role: MemberRole | null;
  trust: Trust;
  /** For the people who work there: until when it may publish without having been checked. */
  verify_by: Ts | null;
  verify_pending: boolean | null;
}
export interface Verification {
  id: Uuid;
  /** Null: about the person, not about a shop. */
  provider_id: Uuid | null;
  state: 'pending' | 'verified' | 'rejected';
  reason: string | null;
  submitted_at: Ts;
  decided_at: Ts | null;
}
export interface VerificationInput {
  provider_id?: Uuid;
  register_no?: string;
  note?: string;
  media_ids?: Uuid[];
}
export interface Member {
  user_id: Uuid;
  first_name: string;
  last_name: string;
  role: MemberRole;
  added_at: Ts;
}

export interface Me {
  id: Uuid;
  first_name: string;
  last_name: string;
  /** Shown to everybody in place of the first name. */
  alias: string | null;
  /** Null: a new alias may be set now. */
  alias_change_from: Ts | null;
  verified: boolean;
  phone: string | null;
  phone_verified: boolean;
  email: string | null;
  email_verified: boolean;
  locale: 'ar' | 'en';
  governorate: GovernorateCode | null;
  role: 'user' | 'admin';
  providers: { id: Uuid; name: string | null; kind: ProviderKind; role: MemberRole }[];
  live_claims: number;
  completed_pickups: number;
  completed_handovers: number;
  free_paused_until: Ts | null;
  home_claims_paused_until: Ts | null;
  unread_notices: number;
  unread_messages: number;
}
export interface Tokens {
  access_token: string;
  expires_in: number;
  refresh_token: string;
  user: Me;
}
/** The same answer whether or not the address has an account. */
export interface CodeSent {
  expires_in: number;
  resend_after: number;
  dev_code: string | null;
}

export interface ProofKit {
  live_key: string;
  qr_token: string;
  pickup_code: string;
}
export interface Handover {
  method: ProofMethod;
  strength: number;
  by_delegate: boolean;
  occurred_at: Ts;
  completed_at: Ts;
  handed_by_name: string | null;
  needs_my_confirmation: boolean;
  confirm_by: Ts | null;
  confirmed_at: Ts | null;
  disputed_at: Ts | null;
}
export interface Claim {
  id: Uuid;
  record_no: string;
  role: Role;
  state: ClaimState;
  end_reason: EndReason | null;
  quantity: number;
  is_free: boolean;
  total_price: Money | null;
  created_at: Ts;
  accept_by: Ts | null;
  accepted_at: Ts | null;
  hold_expires_at: Ts | null;
  server_time: Ts;
  listing: Card;
  provider: { id: Uuid; name: string | null; kind: ProviderKind };
  counterparty: {
    first_name: string | null;
    completed_count: number;
    phone: string | null;
    trust: Trust;
    /** Only for the giver, and only while the request waits for an answer. */
    no_shows_90d: number | null;
  };
  my_phone_shared: boolean;
  pickup:
    | (Point & {
        place: PickupPlace;
        address: Address | null;
        address_note: string | null;
        /** The number the giver left for whoever comes (section 25). */
        phone?: string | null;
        /** Somebody else hands it over. */
        keeper?: { name: string; phone: string | null } | null;
      })
    | null;
  /** A company brings it (section 31). Chosen on the website only, so far. */
  shipping?: {
    carrier: { name_ar: string; name_en: string; phone: string | null };
    sent_at: Ts | null;
    ref: string | null;
  } | null;
  proof_kit: ProofKit | null;
  proof: {
    tap_allowed: boolean;
    type_attempts_left: number;
    code_attempts_left: number;
    code_locked_until: Ts | null;
  };
  handover: Handover | null;
  conversation_id: Uuid | null;
  can_report_until: Ts | null;
}

export interface Presence {
  server_time: Ts;
  show_step: number;
  changes_at: Ts;
  tap_allowed: boolean;
  claim_state: ClaimState;
  poll_after_s: number;
}
export interface Tiles {
  state: TilesState;
  tiles: string[] | null;
  expires_at: Ts | null;
  poll_after_s: number;
}
export interface HandoverEvent {
  client_event_id: Uuid;
  method: Exclude<ProofMethod, 'legacy'>;
  occurred_at: Ts;
  qr?: string;
  number?: string;
  code?: string;
  device_location?: Point & { accuracy_m: number };
}
export interface SyncAnswer {
  client_event_id: Uuid;
  claim_id: Uuid;
  result: SyncResult;
  code: string | null;
  claim: Claim | null;
}

export interface Config {
  app: { name_ar: string; name_en: string; min_version: string };
  server_time: Ts;
  features: { push: boolean; whatsapp: boolean; email: boolean; ai: boolean };
  /** Only what is on may be offered. `password` is for the admin web and never shown here. */
  sign_in: { google_client_id: string | null; email: boolean; password: boolean };
  map: {
    provider: 'openfreemap' | 'selfhosted' | 'maptiler' | 'none';
    tilejson_url: string | null;
    glyphs_url: string | null;
    attribution: string;
  };
  qr_public_keys: { kid: number; key: string }[];
  supported_countries: string[];
  default_governorate: GovernorateCode;
  currency: { code: 'SYP'; label_ar: string; label_en: string };
  limits: {
    min_discount_percent: number;
    free_hold_minutes_default: number;
    max_images: number;
    max_upload_mb: number;
    report_window_h: number;
  };
}
export interface CategoryInfo {
  slug: Category;
  name_ar: string;
  name_en: string;
  price_hint_max: Money;
}
export interface GovernorateInfo {
  code: GovernorateCode;
  name_ar: string;
  name_en: string;
  center: Point;
  bbox: [number, number, number, number];
  active_count: number;
}
export interface Coverage {
  supported: boolean;
  country_code: string | null;
  country_name_ar: string | null;
  country_name_en: string | null;
  governorate: GovernorateCode | null;
}
export interface ListingInput {
  provider_id?: Uuid;
  product_id?: Uuid;
  offer_type: OfferType;
  title: string;
  category: Category;
  description?: string;
  storage_note?: string;
  contains?: Contains[];
  cooked_at?: Ts;
  media_ids?: Uuid[];
  price?: Money;
  original_price?: Money;
  quantity: number;
  unit_label?: string;
  feeds_people?: number;
  max_per_person?: number;
  expiry_date?: string;
  expiry_class?: ExpiryClass;
  pickup_start: Ts;
  pickup_end: Ts;
  hold_minutes?: number;
  lat?: number;
  lng?: number;
  address?: Address;
  pickup_place?: 'door' | 'landmark';
  auto_accept?: boolean;
}
export type ListingPatch = Partial<Omit<ListingInput, 'provider_id' | 'offer_type'>> & {
  status?: 'active' | 'paused';
};
export interface ProviderInput {
  name: string;
  kind: ProviderKind;
  lat: number;
  lng: number;
  address: Address;
  /** Null empties it. */
  phone?: string | null;
  phone_public?: boolean;
  photo_media_id?: Uuid | null;
}

export interface FeedFilters {
  lat?: number;
  lng?: number;
  radius_km?: number;
  governorate?: GovernorateCode;
  q?: string;
  offer_type?: OfferType;
  category?: Category;
  provider_kind?: ProviderKind;
  provider_id?: Uuid;
  verified?: true;
  ids?: string;
  sort?: 'nearest' | 'ending_soon' | 'newest' | 'discount';
}
/** What a visitor sees of an offer. No price, no giver, no place more exact than a quarter: that is for members. */
export interface Teaser {
  id: Uuid;
  offer_type: OfferType;
  title: string;
  category: Category;
  image: Image | null;
  governorate: GovernorateCode;
  area: Area;
  discount_percent: number | null;
  expiry_date: string | null;
  expiry_class: string | null;
  pickup_end: Ts;
}
export type TeaserFilters = Pick<FeedFilters, 'governorate' | 'category' | 'offer_type'>;
export interface TeaserPage {
  items: Teaser[];
  /** Counts up to 1,000, and then `capped` is true. */
  total: number;
  capped: boolean;
}
/** Offers in every governorate, for the visitor's map. */
export interface PublicMap {
  items: { governorate: GovernorateCode; offers: number; free: number }[];
  total: number;
}
export type MapFilters = Pick<FeedFilters, 'offer_type' | 'category' | 'q' | 'verified'>;
export interface MapPlace extends Point {
  key: string;
  kind: 'provider' | 'home_area';
  exact: boolean;
  name: string | null;
  verified: boolean;
  provider_kind: ProviderKind;
  listing_count: number;
  free_count: number;
  from_price: Money | null;
  listing_ids: Uuid[];
}
export interface MapCluster extends Point {
  count: number;
  free_count: number;
  bbox: [number, number, number, number];
}
export interface MapResponse {
  mode: 'places' | 'clusters';
  places: MapPlace[];
  clusters: MapCluster[];
}

export interface Conversation {
  id: Uuid;
  listing_id: Uuid;
  listing_title: string;
  claim_id: Uuid | null;
  role: Role;
  with: { name: string; kind: ProviderKind | null };
  last_message: string | null;
  last_message_at: Ts;
  unread_count: number;
  can_send: boolean;
  /** Somebody switched off their chat. What is reserved between the two can still be talked about. */
  closed_by: 'me' | 'them' | null;
}
/** A page of messages, and how the conversation stands. */
export interface Thread extends Page<Message> {
  can_send: boolean;
  closed_by: 'me' | 'them' | null;
  read_to: Uuid | null;
}
export interface Message {
  id: Uuid;
  client_id: Uuid;
  mine: boolean;
  sender_name: string;
  content: string;
  created_at: Ts;
}
export interface Notice {
  id: Uuid;
  type: NoticeType;
  data: {
    claim_id?: Uuid;
    listing_id?: Uuid;
    conversation_id?: Uuid;
    title?: string;
    name?: string;
    until?: Ts;
    /** `verification_result`, `verify_reminder`, `shop_news`. */
    provider_id?: Uuid;
    /** `verification_result`: verified or rejected. `paid_shop`, `paid_payer`: what happened.
     * `turn_ready`: reserved, or awaiting_giver at a home. */
    state?: string;
    /** Paid for somebody else (section 23). `left`: portions that nobody has taken yet. */
    paid_id?: Uuid;
    left?: number;
    /** The answer to a request to move a verified shop. Its mark stays either way. */
    move?: boolean;
    reason?: string;
    days_left?: number;
    /** `shop_news` (section 29): how many offers the shop has put up; `listing_id` is the newest. */
    count?: number;
    /** `shipping` (section 31): who brings it. */
    company_ar?: string;
    company_en?: string;
  };
  read: boolean;
  created_at: Ts;
}
export interface Block {
  id: Uuid;
  first_name: string;
  created_at: Ts;
}
