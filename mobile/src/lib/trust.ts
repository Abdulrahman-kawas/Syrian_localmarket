import type { Trust } from '@/api/types';
import type { I18n } from '@/i18n';

/** What a person sees about somebody's record: a mark with its word, and one plain sentence of numbers. */
export interface TrustWords {
  mark: 'verified' | 'phone' | null;
  /** The word that belongs to the mark: shape and colour never speak alone. */
  label: string | null;
  numbers: string;
  alias: string | null;
}

export function trustWords(trust: Trust, { t, count }: I18n): TrustWords {
  const mark = trust.verified ? 'verified' : trust.phone_confirmed ? 'phone' : null;
  return {
    mark,
    label: mark && t(`trust.${mark}`),
    numbers:
      trust.deals > 0
        ? t('trust.line', {
            deals: count('trust.deals', trust.deals),
            people: count('trust.people', trust.people),
          })
        : t('trust.new'),
    alias: trust.alias ? t('trust.alias') : null,
  };
}
