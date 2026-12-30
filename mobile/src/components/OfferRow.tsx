import { memo } from 'react';
import type { Card } from '@/api/types';
import { useI18n } from '@/i18n';
import { expiryIsNear, whereLine } from '@/lib/describe';
import { parts } from '@/looks/parts';
import { courseState } from './timeCourse';

interface OfferRowProps {
  card: Card;
  index: number;
  now: Date;
  onPress: (id: string) => void;
}

/** One offer in a list, put into words here and drawn by the look. */
export const OfferRow = memo(function OfferRow({ card, index, now, onPress }: OfferRowProps) {
  const i18n = useI18n();
  const { t, price, number, until, date, count } = i18n;
  const ends = new Date(card.pickup_end);
  const course = courseState(new Date(card.pickup_start), ends, now);
  const { verified, deals } = card.provider;
  const where = i18n.list([whereLine(card, i18n), deals > 0 && count('trust.deals', deals)]);
  const closes = until(ends, now);
  const free = card.offer_type === 'free';
  const expiry =
    card.expiry_date && expiryIsNear(card, now)
      ? t('offers.expiry', { date: date(card.expiry_date, true) })
      : null;
  const cost = free
    ? `${t('offers.sakbeh')}. ${t('offers.noMoney')}`
    : `${price(Number(card.price))}. ${t('offers.was', { price: price(Number(card.original_price)) })}`;
  return (
    <parts.Offer
      index={index}
      onPress={() => onPress(card.id)}
      spoken={[card.title, verified && t('trust.verified'), where, cost, closes, expiry]
        .filter(Boolean)
        .join('. ')}
      title={card.title}
      where={where}
      verified={verified}
      expiry={expiry}
      price={
        free
          ? null
          : {
              now: price(Number(card.price)),
              was: number(Number(card.original_price)),
              discount: card.discount_percent ? t('offers.discount', { n: card.discount_percent }) : null,
            }
      }
      free={{ tag: t('offers.sakbeh'), note: t('offers.noMoney') }}
      time={{ ...course, text: closes }}
      image={card.image}
      category={card.category}
    />
  );
});
