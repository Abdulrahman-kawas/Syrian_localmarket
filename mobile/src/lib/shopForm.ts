import type { Image, Point, Provider, ProviderInput, ProviderKind } from '@/api/types';
import type { StringKey } from '@/i18n';
import { metresBetween } from '@/map/geo';
import { addressForm, emptyAddress, findable, holdsNumber, toAddress, type AddressForm } from './address';
import { localPhone, shopPhone } from './validate';

export interface ShopFields {
  name: string;
  kind: ProviderKind | null;
  address: AddressForm;
  phone: string;
  phonePublic: boolean;
  photos: Image[];
}
export const emptyShop: ShopFields = {
  name: '',
  kind: null,
  address: emptyAddress,
  phone: '',
  phonePublic: true,
  photos: [],
};
export const shopFields = (shop: Provider): ShopFields => ({
  name: shop.name ?? '',
  kind: shop.kind,
  address: addressForm(shop.address, shop.address_note),
  phone: shop.phone ? localPhone(shop.phone) : '',
  phonePublic: shop.phone_public ?? true,
  photos: shop.photo ? [shop.photo] : [],
});

/** What is wrong with an address, or null. `needed`: somebody has to be able to find the place. */
export const addressProblem = (address: AddressForm, needed: boolean): StringKey | null =>
  Object.values(address).some(holdsNumber)
    ? 'invalid.addressNumber'
    : needed && !findable(address)
      ? 'invalid.address'
      : null;

export type ShopProblems = Partial<Record<'name' | 'kind' | 'place' | 'address' | 'phone', StringKey>>;
/** A shop from before addresses had parts may still be changed without one. */
export function checkShop(form: ShopFields, at: Point | null, isNew: boolean): ShopProblems {
  const problems: ShopProblems = {};
  if (form.name.trim().length < 2) problems.name = 'invalid.name';
  if (!form.kind) problems.kind = 'invalid.kind';
  if (!at) problems.place = 'invalid.location';
  const address = addressProblem(form.address, isNew);
  if (address) problems.address = address;
  if (form.phone.trim() && !shopPhone(form.phone)) problems.phone = 'invalid.shopPhone';
  return problems;
}

/** Call only when `checkShop` found nothing. */
export const toProvider = (form: ShopFields, kind: ProviderKind, at: Point): ProviderInput => ({
  name: form.name.trim(),
  kind,
  lat: Math.round(at.lat * 1e6) / 1e6,
  lng: Math.round(at.lng * 1e6) / 1e6,
  address: toAddress(form.address),
  phone: shopPhone(form.phone),
  phone_public: form.phonePublic,
  photo_media_id: form.photos[0]?.id ?? null,
});

const MOVED_M = 100;
/** Metres a checked shop's pin was moved when that has to be checked again, or null. */
export function farMove(shop: Provider, at: Point | null): number | null {
  if (!at || !shop.trust.verified) return null;
  const metres = metresBetween(shop.location, at);
  return metres > MOVED_M ? metres : null;
}
