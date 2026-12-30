import { memo } from 'react';
import { StyleSheet } from 'react-native';
import type { Claim } from '@/api/types';
import { useI18n } from '@/i18n';
import { isAgreed, otherSide, outcome } from '@/lib/describe';
import { GovernorateScope, useTheme } from '@/theme/ThemeProvider';
import { parts } from '@/looks/parts';
import { FoodPhoto } from './FoodPhoto';
import { courseState } from './timeCourse';
import { Txt } from './Txt';

interface ClaimRowProps {
  claim: Claim;
  index: number;
  now: Date;
  saved?: boolean;
  onPress: (id: string) => void;
}

/** One appointment: what, with whom, and what happens next. */
export const ClaimRow = memo(function ClaimRow(props: ClaimRowProps) {
  return (
    <GovernorateScope code={props.claim.listing.governorate}>
      <Row {...props} />
    </GovernorateScope>
  );
});

function Row({ claim, index, now, saved, onPress }: ClaimRowProps) {
  const i18n = useI18n();
  const { t, until, moment } = i18n;
  const { colors, accent } = useTheme();
  const other = otherSide(claim, i18n);
  const giver = claim.role === 'giver';
  const waiting = claim.state === 'awaiting_giver';
  const deadline = waiting ? claim.accept_by : claim.hold_expires_at;
  const live = waiting || claim.state === 'reserved';
  const agreed = isAgreed(claim.handover);
  const who = giver
    ? t(waiting ? 'claim.awaiting.giver' : 'claim.reserved.giver', { name: other })
    : waiting
      ? t('claim.awaiting')
      : t('claim.from', { name: other });
  const course = deadline
    ? courseState(new Date(claim.accepted_at ?? claim.created_at), new Date(deadline), now)
    : null;
  const ended = saved
    ? t('finish.saved')
    : claim.state === 'completed'
      ? agreed
        ? i18n.list([
            outcome(claim, i18n),
            moment(new Date(claim.handover?.occurred_at ?? claim.created_at), now),
          ])
        : outcome(claim, i18n)
      : claim.end_reason
        ? t(`end.${claim.end_reason}`)
        : t('claim.ended');
  return (
    <parts.Row
      index={index}
      onPress={() => onPress(claim.id)}
      photo={<FoodPhoto image={claim.listing.image} category={claim.listing.category} style={styles.photo} />}
    >
      <Txt variant="heading" numberOfLines={2}>
        {claim.quantity > 1 ? `${i18n.number(claim.quantity)} × ${claim.listing.title}` : claim.listing.title}
      </Txt>
      <Txt
        variant="bodyBold"
        color={giver && waiting ? accent : colors.inkSoft}
        numberOfLines={1}
        style={styles.who}
      >
        {who}
      </Txt>
      {live && course && deadline && !saved ? (
        <parts.TimeLeft {...course} text={until(new Date(deadline), now)} />
      ) : (
        <Txt
          variant="metaBold"
          color={
            saved || (claim.state === 'completed' && !agreed)
              ? colors.urgent
              : agreed
                ? colors.ok
                : colors.inkSoft
          }
          numberOfLines={2}
        >
          {ended}
        </Txt>
      )}
    </parts.Row>
  );
}

const styles = StyleSheet.create({
  who: { marginTop: -2 },
  photo: { width: 96 },
});
