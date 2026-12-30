import { useI18n } from '@/i18n';
import { parts } from '@/looks/parts';
import { lockHaptic } from './haptics';

interface MeetingProps {
  giver: string;
  receiver: string;
  /** True once both sides agree that the food changed hands. */
  together: boolean;
}

/** Who gave and who received, side by side: the picture at the end of every handover. */
export function Meeting({ giver, receiver, together }: MeetingProps) {
  const { t } = useI18n();
  return (
    <parts.Meeting
      from={t('handover.from')}
      giver={giver}
      to={t('handover.to')}
      receiver={receiver}
      together={together}
      onTogether={lockHaptic}
    />
  );
}
