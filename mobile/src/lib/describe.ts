import type { Area, Card, Claim, ProviderKind } from '@/api/types';
import type { I18n } from '@/i18n';
import { daysUntil } from '@/i18n/format';

export const areaName = (area: Area, i18n: I18n): string =>
  i18n.language === 'ar' ? area.name_ar : area.name_en;

/** "Al-Amal bakery", an alias, or "a home in Bab Touma". */
export function giverName(card: Pick<Card, 'provider' | 'area'>, i18n: I18n): string {
  return card.provider.name ?? i18n.t('common.home', { area: areaName(card.area, i18n) });
}

export function whereLine(card: Card, i18n: I18n): string {
  const { name, kind } = card.provider;
  // An alias says nothing about where: the area stays beside it.
  const place =
    name && isHome(kind)
      ? i18n.list([name, i18n.t('common.home', { area: areaName(card.area, i18n) })])
      : giverName(card, i18n);
  return card.distance_m === null
    ? place
    : i18n.t('offers.where', { distance: i18n.distance(card.distance_m, !card.location_exact), place });
}

const NEAR_EXPIRY_DAYS = 14;
/** Rows show the expiry date only when it is close enough to matter. */
export const expiryIsNear = (card: Pick<Card, 'expiry_date'>, now: Date): boolean =>
  card.expiry_date !== null && daysUntil(card.expiry_date, now) <= NEAR_EXPIRY_DAYS;

export function priceText(amount: string | null, i18n: I18n): string {
  return amount === null ? i18n.t('offers.sakbeh') : i18n.price(Number(amount));
}

/** The person or shop on the other side of a claim, as far as the caller may know. */
export function otherSide(claim: Claim, i18n: I18n): string {
  if (claim.role === 'giver') return claim.counterparty.first_name ?? i18n.t('handover.to');
  return claim.provider.name ?? claim.counterparty.first_name ?? i18n.t('common.homePlain');
}

export const isHome = (kind: ProviderKind): boolean => kind === 'individual';
export const isWholesale = (kind: ProviderKind): boolean =>
  kind === 'wholesaler' || kind === 'warehouse' || kind === 'factory';

/** A handover that only one side has declared is not finished until the other side agrees. */
export const isAgreed = (handover: Claim['handover']): boolean =>
  handover !== null && (handover.method !== 'attest' || handover.confirmed_at !== null);

/** What a completed claim amounts to, in one sentence. */
export function outcome(claim: Claim, i18n: I18n): string {
  const { handover } = claim;
  const name = otherSide(claim, i18n);
  if (handover?.disputed_at) return i18n.t('done.disputed');
  if (handover?.needs_my_confirmation) {
    return i18n.t(claim.role === 'giver' ? 'confirm.giver' : 'confirm.receiver', { name });
  }
  if (!isAgreed(handover)) return i18n.t('done.unconfirmed', { name });
  return i18n.t(claim.is_free ? 'done.free' : 'done.sale');
}
