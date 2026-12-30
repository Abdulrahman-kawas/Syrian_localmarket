import { useI18n } from '@/i18n';
import { parts } from '@/looks/parts';

/** سكبة: the plate you send next door. The same mark on every free meal. */
export function SakbehTag() {
  const { t } = useI18n();
  return <parts.FreeTag text={t('offers.sakbeh')} />;
}

/** How much below the usual price. */
export function DiscountTag({ percent }: { percent: number }) {
  const { t } = useI18n();
  return <parts.DiscountTag text={t('offers.discount', { n: percent })} />;
}
