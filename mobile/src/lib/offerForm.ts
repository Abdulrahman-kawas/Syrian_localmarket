import type {
  Category,
  Contains,
  ExpiryClass,
  ListingInput,
  OfferType,
  Point,
  Product,
  ProviderKind,
  Uuid,
} from '@/api/types';
import type { StringKey } from '@/i18n';
import { damascusDay } from '@/i18n/format';
import { addressForm, emptyAddress, toAddress, type AddressForm } from './address';
import { toTs } from './clock';
import { addressProblem } from './shopForm';
import { amount, calendarDay } from './validate';

export type CookedAgo = '0' | '2' | '6' | '12';
export interface OfferForm {
  /** null: from my home. */
  providerId: Uuid | null;
  type: OfferType;
  /** A fixed product whose name was taken as it is. */
  productId: Uuid | null;
  title: string;
  category: Category | null;
  portions: number;
  feeds: number;
  quantity: string;
  unit: string;
  maxPerPerson: string;
  originalPrice: string;
  price: string;
  cookedAgo: CookedAgo | null;
  contains: Contains[];
  expiryClass: ExpiryClass | null;
  day: string;
  month: string;
  year: string;
  /** null: from now. Otherwise a timestamp. */
  start: string | null;
  end: string | null;
  place: 'landmark' | 'door';
  address: AddressForm;
  hold: '30' | '60' | '120' | '180';
  autoAccept: boolean;
  description: string;
  storage: string;
}

export const emptyForm: OfferForm = {
  providerId: null,
  type: 'free',
  productId: null,
  title: '',
  category: null,
  portions: 1,
  feeds: 1,
  quantity: '',
  unit: '',
  maxPerPerson: '',
  originalPrice: '',
  price: '',
  cookedAgo: null,
  contains: [],
  expiryClass: null,
  day: '',
  month: '',
  year: '',
  start: null,
  end: null,
  place: 'landmark',
  address: emptyAddress,
  hold: '60',
  autoAccept: false,
  description: '',
  storage: '',
};

/** Taking a ready name also answers what it is and how it is sold. */
export const takeProduct = (product: Product, language: 'ar' | 'en'): Partial<OfferForm> => ({
  productId: product.id,
  title: language === 'ar' ? product.name_ar : product.name_en,
  category: product.category,
  ...(product.unit_label ? { unit: product.unit_label } : {}),
});

const MINUTE = 60_000;
const HOUR = 60 * MINUTE;
const HALF_HOUR = 30 * MINUTE;
export const MIN_DISCOUNT = 10;

const HOME_HOURS = [1, 2, 3, 4, 6, 8, 12, 23];
const SHOP_HOURS = [2, 4, 6, 8, 12, 24, 48, 72, 6 * 24];

/** Round clock times to choose from, instead of a wheel of hours and minutes. */
export function endChoices(now: Date, start: string | null, home: boolean, chosen?: string | null): string[] {
  const from = Math.max(now.getTime(), start ? Date.parse(start) : 0);
  const choices = (home ? HOME_HOURS : SHOP_HOURS)
    .map((hours) => Math.ceil((from + hours * HOUR) / HALF_HOUR) * HALF_HOUR)
    .filter((at) => home || at <= now.getTime() + 7 * 24 * HOUR)
    .map((at) => toTs(new Date(at)));
  // The choices move with the clock; what was already chosen stays on the screen.
  return chosen && !choices.includes(chosen) ? [...choices, chosen].sort() : choices;
}
/** About three hours from a home, eight from a shop: right for most offers, so nobody has to choose. */
export const usualEnd = (now: Date, start: string | null, home: boolean): string =>
  endChoices(now, start, home)[home ? 2 : 3] ?? toTs(new Date(now.getTime() + 3 * HOUR));
export function startChoices(now: Date): string[] {
  return [1, 2, 3, 5, 8, 12].map((hours) =>
    toTs(new Date(Math.ceil((now.getTime() + hours * HOUR) / HALF_HOUR) * HALF_HOUR)),
  );
}

export const mostOf = (form: OfferForm, home: boolean): number =>
  form.type === 'free' ? (home ? 10 : 500) : home ? 20 : 60_000;

export type Field =
  | 'title'
  | 'category'
  | 'originalPrice'
  | 'price'
  | 'quantity'
  | 'expiry'
  | 'cookedAt'
  | 'location'
  | 'address'
  | 'window';
export type Problems = Partial<Record<Field, { key: StringKey; n?: number }>>;

export function discountOf(form: OfferForm): number | null {
  const [usual, reduced] = [amount(form.originalPrice), amount(form.price)];
  if (!usual || reduced === null) return null;
  return Math.floor((1 - reduced / usual) * 100);
}

/** Who meets at a landmark does not give away the building and the floor. */
const handoverAddress = ({ place, address }: OfferForm): AddressForm =>
  place === 'door' ? address : { ...address, building: '', floor: '' };

export function checkForm(form: OfferForm, home: boolean, at: Point | null, now: Date): Problems {
  const problems: Problems = {};
  if (form.title.trim().length < 2) problems.title = { key: 'invalid.title' };
  if (!form.category) problems.category = { key: 'invalid.category' };
  const most = mostOf(form, home);
  const count = form.type === 'sale' ? Number(form.quantity) : form.portions;
  if (!(count >= 1 && count <= most)) problems.quantity = { key: 'invalid.quantity', n: most };
  if (form.type === 'sale') {
    const usual = amount(form.originalPrice);
    const reduced = amount(form.price);
    if (!usual) problems.originalPrice = { key: 'invalid.price' };
    if (!reduced) problems.price = { key: 'invalid.price' };
    else if (usual && reduced > usual * (1 - MIN_DISCOUNT / 100)) {
      problems.price = { key: 'invalid.discount', n: MIN_DISCOUNT };
    }
  }
  if (home && form.category === 'cooked' && !form.cookedAgo) problems.cookedAt = { key: 'invalid.cookedAt' };
  if (form.expiryClass) {
    const day = calendarDay(form.day, form.month, form.year);
    const lastPickup = form.end ? damascusDay(new Date(form.end)) : damascusDay(now);
    if (!day) problems.expiry = { key: 'invalid.expiry' };
    else if (form.expiryClass === 'use_by' && day < lastPickup) problems.expiry = { key: 'invalid.useBy' };
  }
  const start = form.start ? Date.parse(form.start) : now.getTime();
  if (!form.end || Date.parse(form.end) <= Math.max(start, now.getTime())) {
    problems.window = { key: 'invalid.window' };
  }
  if (home) {
    if (!at) problems.location = { key: 'invalid.location' };
    const address = addressProblem(handoverAddress(form), true);
    if (address) problems.address = { key: address };
  }
  return problems;
}

/** Call only when `checkForm` found nothing. */
export function toListing(
  form: OfferForm,
  home: boolean,
  at: Point | null,
  mediaIds: Uuid[],
  now: Date,
): ListingInput {
  const sale = form.type === 'sale';
  const text = (value: string) => value.trim() || undefined;
  const money = (value: string) => (amount(value) ?? 0).toFixed(2);
  return {
    provider_id: form.providerId ?? undefined,
    product_id: form.productId ?? undefined,
    offer_type: form.type,
    title: form.title.trim(),
    category: form.category ?? 'other_food',
    description: text(form.description),
    storage_note: text(form.storage),
    contains: form.contains,
    cooked_at:
      form.category === 'cooked' && form.cookedAgo
        ? toTs(new Date(now.getTime() - Number(form.cookedAgo) * HOUR - MINUTE))
        : undefined,
    media_ids: mediaIds,
    price: sale ? money(form.price) : undefined,
    original_price: sale ? money(form.originalPrice) : undefined,
    quantity: sale ? Number(form.quantity) : form.portions,
    unit_label: sale ? text(form.unit) : undefined,
    feeds_people: sale ? undefined : form.feeds,
    max_per_person: sale && Number(form.maxPerPerson) > 0 ? Number(form.maxPerPerson) : undefined,
    expiry_date: form.expiryClass ? (calendarDay(form.day, form.month, form.year) ?? undefined) : undefined,
    expiry_class: form.expiryClass ?? undefined,
    pickup_start: form.start ?? toTs(now),
    pickup_end: form.end ?? toTs(now),
    hold_minutes: sale ? undefined : Number(form.hold),
    ...(home && at
      ? {
          lat: Math.round(at.lat * 1e6) / 1e6,
          lng: Math.round(at.lng * 1e6) / 1e6,
          address: toAddress(handoverAddress(form)),
          pickup_place: form.place,
          auto_accept: form.place === 'landmark' && form.autoAccept,
        }
      : {}),
  };
}

const NO_QUESTION: ReadonlySet<ProviderKind> = new Set(['wholesaler', 'warehouse', 'factory']);

/**
 * Two zeros were cut from the currency, and people still say the old amounts. A price far above what the food
 * can cost gets one question. Returns the amount that was probably meant.
 */
export function oldPoundsGuess(
  form: OfferForm,
  kind: ProviderKind,
  hintMax: number | undefined,
): number | null {
  const usual = amount(form.originalPrice);
  if (form.type !== 'sale' || !usual || !hintMax || NO_QUESTION.has(kind) || usual <= hintMax) return null;
  return usual / 100;
}

const DRAFT_KEYS = Object.keys(emptyForm) as (keyof OfferForm)[];
/** A draft from an older version, or from yesterday, keeps only what still makes sense. */
export function parseDraft(raw: string | null, now: Date): OfferForm | null {
  try {
    const saved = JSON.parse(raw || 'null') as Partial<OfferForm> | null;
    if (!saved || typeof saved.title !== 'string') return null;
    const form: OfferForm = { ...emptyForm };
    for (const key of DRAFT_KEYS) {
      if (key in saved) Object.assign(form, { [key]: saved[key] });
    }
    // Drafts from before addresses had parts hold one line.
    if (typeof form.address !== 'object') form.address = addressForm(null, String(form.address));
    if (form.start && Date.parse(form.start) < now.getTime()) form.start = null;
    if (form.end && Date.parse(form.end) < now.getTime() + HALF_HOUR) form.end = null;
    return form;
  } catch {
    return null;
  }
}
export const isWorthKeeping = (form: OfferForm): boolean =>
  form.title.trim() !== '' || form.category !== null || form.price !== '';
