import type { Teaser } from '@/api/types';
import { courseState } from '@/components/timeCourse';
import { useI18n } from '@/i18n';
import { areaName } from '@/lib/describe';
import { parts } from '@/looks/parts';

/** A visitor is not told when the pickup began, so one step stands for one hour. */
const COURSE_MS = 8 * 60 * 60 * 1000;

interface TeaserRowProps {
  teaser: Teaser;
  index: number;
  now: Date;
  onPress: (id: string) => void;
}

/** An offer as a visitor sees it: what and until when. The price, the giver and the place come after signing in. */
export function TeaserRow({ teaser, index, now, onPress }: TeaserRowProps) {
  const i18n = useI18n();
  const { t, until, date } = i18n;
  const ends = new Date(teaser.pickup_end);
  const where = areaName(teaser.area, i18n);
  const closes = until(ends, now);
  const expiry = teaser.expiry_date ? t('offers.expiry', { date: date(teaser.expiry_date, true) }) : null;
  const free = teaser.offer_type === 'free';
  const discount = teaser.discount_percent ? t('offers.discount', { n: teaser.discount_percent }) : null;
  const cost = free
    ? `${t('offers.sakbeh')}. ${t('offers.noMoney')}`
    : [discount, t('visitor.price')].filter(Boolean).join('. ');
  return (
    <parts.Offer
      index={index}
      onPress={() => onPress(teaser.id)}
      spoken={[teaser.title, where, cost, expiry, closes].filter(Boolean).join('. ')}
      title={teaser.title}
      where={where}
      verified={false}
      expiry={expiry}
      price={null}
      hidden={free ? undefined : { discount, note: t('visitor.price') }}
      free={{ tag: t('offers.sakbeh'), note: t('offers.noMoney') }}
      time={{ ...courseState(new Date(ends.getTime() - COURSE_MS), ends, now), text: closes }}
      image={teaser.image}
      category={teaser.category}
    />
  );
}
