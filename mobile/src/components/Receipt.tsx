import { useState, useEffect } from 'react';
import type { Claim } from '@/api/types';
import { useI18n } from '@/i18n';
import { isAgreed, otherSide, outcome } from '@/lib/describe';
import { useNow } from '@/lib/useNow';
import { useUser } from '@/state/session';
import { Banner } from './Banner';
import { Facts } from './Facts';
import { Meeting } from './Meeting';
import { parts } from '@/looks/parts';

/** The record of a finished handover: who gave, who received, what, when and how it was proved. */
export function Receipt({ claim, fresh }: { claim: Claim; fresh?: boolean }) {
  const i18n = useI18n();
  const { t } = i18n;
  const now = useNow();
  const me = useUser()?.first_name ?? '';
  const other = otherSide(claim, i18n);
  const [ready, setReady] = useState(!fresh);
  useEffect(() => {
    if (ready) return;
    // One beat apart, so the eye sees two sides before they become one.
    const timer = setTimeout(() => setReady(true), 250);
    return () => clearTimeout(timer);
  }, [ready]);

  const { handover } = claim;
  if (!handover) return null;
  const giver = claim.role === 'giver';
  return (
    <parts.Receipt
      title={outcome(claim, i18n)}
      meeting={
        <Meeting
          giver={giver ? (claim.provider.name ?? me) : other}
          receiver={giver ? other : me}
          together={ready && isAgreed(handover)}
        />
      }
    >
      {handover.disputed_at ? <Banner kind="urgent" text={t('receipt.disputed')} /> : null}
      <Facts
        facts={[
          {
            label: t('receipt.what'),
            value:
              claim.quantity > 1
                ? `${i18n.number(claim.quantity)} × ${claim.listing.title}`
                : claim.listing.title,
          },
          claim.total_price !== null && {
            label: t('claim.total'),
            value: i18n.price(Number(claim.total_price)),
          },
          { label: t('receipt.when'), value: i18n.moment(new Date(handover.occurred_at), now) },
          {
            label: t('receipt.how'),
            value: [
              t('receipt.strength', { method: t(`proof.${handover.method}`), n: handover.strength }),
              handover.by_delegate && t('receipt.delegate'),
            ]
              .filter(Boolean)
              .join('، '),
          },
          handover.handed_by_name !== null && {
            label: t('receipt.handedBy'),
            value: handover.handed_by_name,
          },
          { label: t('receipt.record'), value: claim.record_no },
        ]}
      />
    </parts.Receipt>
  );
}
