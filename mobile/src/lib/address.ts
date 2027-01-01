import type { Address, Area } from '@/api/types';
import type { I18n } from '@/i18n';
import { toLatinDigits } from '@/i18n/format';
import { areaName } from './describe';
import { foldWords } from './fold';

/** What people type. Empty stays empty until it is sent. */
export type AddressForm = Record<keyof Address, string>;
export type AddressPart = keyof Address;
type Known = Pick<Address, 'street' | 'quarter'>;

/** Longest text of each part, as the server takes it. */
export const LONGEST: Record<AddressPart, number> = {
  street: 80,
  building: 40,
  floor: 20,
  landmark: 120,
  quarter: 60,
};
export const emptyAddress: AddressForm = { quarter: '', street: '', building: '', floor: '', landmark: '' };

/** A place saved before addresses had parts keeps its one line where it fits best. */
export const addressForm = (address: Address | null, note: string | null): AddressForm => ({
  quarter: address?.quarter ?? '',
  street: address?.street ?? '',
  building: address?.building ?? '',
  floor: address?.floor ?? '',
  landmark: address ? (address.landmark ?? '') : (note ?? '').slice(0, LONGEST.landmark),
});

export const toAddress = (form: AddressForm): Address => {
  const part = (key: AddressPart) => form[key].trim() || null;
  return {
    quarter: part('quarter'),
    street: part('street'),
    building: part('building'),
    floor: part('floor'),
    landmark: part('landmark'),
  };
};

/** Many streets have no name on any sign, so a landmark is as good as a street. */
export const findable = (form: AddressForm): boolean =>
  form.street.trim().length >= 2 || form.landmark.trim().length >= 2;

/** The server refuses five digits in a row, so that no phone number ends up in an address. */
export const holdsNumber = (text: string): boolean => /\d{5}/.test(toLatinDigits(text));

/** "12" needs a word before it, "the blue building" does not. */
export function numbered(address: Address | null, key: 'building' | 'floor', { t }: I18n): string | null {
  const value = address?.[key] ?? null;
  return value && /^[\p{N}\s/-]+$/u.test(value) ? t(`address.${key}.n`, { n: value }) : value;
}

/** An address in the order in which one looks for it. The old single line where there are no parts. */
export const addressText = (address: Address | null, note: string | null, i18n: I18n): string =>
  address
    ? i18n.list([
        address.street,
        numbered(address, 'building', i18n),
        numbered(address, 'floor', i18n),
        address.landmark,
        address.quarter,
      ])
    : (note ?? '');

/** The address and the area it lies in. Often the quarter that was typed is that area: said once. */
export const placeText = (
  { address, address_note, area }: { address: Address | null; address_note: string | null; area: Area },
  i18n: I18n,
): string =>
  i18n.list([
    addressText(address, address_note, i18n),
    address?.quarter === area.name_ar ? null : areaName(area, i18n),
  ]);

/** What was found on the map goes into the form. What somebody typed there stays, unless it came from the map too. */
export function fillFrom(form: AddressForm, found: Known | null, before: Known | null): AddressForm {
  const take = (key: 'street' | 'quarter') => found?.[key] || (form[key] === before?.[key] ? '' : form[key]);
  return { ...form, street: take('street'), quarter: take('quarter') };
}

/** Words that say what a shop is, not which one. */
const COMMON = new Set(
  foldWords(
    'محل محلات فرن مخبز افران مخابز مطعم مطاعم سوبرماركت ماركت بقالية سمانة حلويات معجنات شاورما فلافل خضرة خضار ملحمة لحمة قصاب لحام معمل مصنع شركة مؤسسة صيدلية shop store bakery restaurant market supermarket sweets butcher pharmacy factory company the',
  ),
);
/** Two spellings of one shop: every word that names the one with fewer words is in the other. */
export function sameName(one: string, other: string): boolean {
  const names = [one, other].map((name) => {
    const words = foldWords(name);
    const own = words.filter((word) => !COMMON.has(word));
    return own.length > 0 ? own : words;
  });
  const [few, many] = names.sort((a, b) => a.length - b.length);
  return few.length > 0 && few.every((word) => many.includes(word));
}
