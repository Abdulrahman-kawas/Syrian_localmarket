import type { Provider, Uuid, Verification } from '@/api/types';

const DAY = 24 * 60 * 60_000;

/** Where a shop stands with being checked, as the people who work there see it. */
export type Standing =
  | { state: 'verified' }
  | { state: 'pending' }
  | { state: 'stopped' }
  /** `daysLeft` is null when there is no deadline. */
  | { state: 'open'; daysLeft: number | null };

export function standingOf(
  shop: Pick<Provider, 'trust' | 'verify_by' | 'verify_pending'>,
  now: Date,
): Standing {
  if (shop.trust.verified) return { state: 'verified' };
  // While a request waits for an answer the deadline does not bite.
  if (shop.verify_pending) return { state: 'pending' };
  if (!shop.verify_by) return { state: 'open', daysLeft: null };
  const left = Date.parse(shop.verify_by) - now.getTime();
  return left <= 0 ? { state: 'stopped' } : { state: 'open', daysLeft: Math.ceil(left / DAY) };
}

/** The newest request about one shop, or about the person when `providerId` is null. */
export const lastRequest = (
  requests: readonly Verification[] | undefined,
  providerId: Uuid | null,
): Verification | null => requests?.find((request) => request.provider_id === providerId) ?? null;
