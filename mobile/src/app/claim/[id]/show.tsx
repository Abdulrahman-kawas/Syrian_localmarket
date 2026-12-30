import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useMemo } from 'react';
import { StyleSheet, useWindowDimensions, View } from 'react-native';
import { useClaim } from '@/api/queries';
import type { ProofKit, Uuid } from '@/api/types';
import { Banner } from '@/components/Banner';
import { Loading } from '@/components/Loading';
import { LiveNumber } from '@/components/NumberTiles';
import { QrSquare } from '@/components/QrSquare';
import { Screen } from '@/components/Screen';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { fromBase64Url, liveNumber, qrText, STEP_SECONDS } from '@/lib/proof';
import { useBrightScreen } from '@/lib/useBrightScreen';
import { usePresence } from '@/lib/usePresence';
import { savedKit } from '@/state/kits';
import { GovernorateScope, useTheme } from '@/theme/ThemeProvider';
import { space } from '@/theme/tokens';

export default function ShowScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useI18n();
  const query = useClaim(id);
  const claim = query.data;
  // The phone keeps what it needs from the moment of the reservation, so this works in a basement too.
  const kit = claim?.proof_kit ?? savedKit(id);
  const over = claim !== undefined && claim.state !== 'reserved';
  useEffect(() => {
    if (over) router.dismissTo({ pathname: '/claim/[id]', params: { id, just: '1' } });
  }, [over, id]);

  if (!kit || over) {
    return (
      <Screen flush title={t('show.title')}>
        <Loading error={query.error} onRetry={() => void query.refetch()} />
      </Screen>
    );
  }
  return (
    <GovernorateScope code={claim?.listing.governorate ?? 'SY-DI'}>
      <Showing id={id} kit={kit} refresh={() => void query.refetch()} />
    </GovernorateScope>
  );
}

function Showing({ id, kit, refresh }: { id: Uuid; kit: ProofKit; refresh: () => void }) {
  const { t, digits } = useI18n();
  const { colors } = useTheme();
  const { width, height } = useWindowDimensions();
  const { step, secondsLeft, changesAt, offline, tapAllowed, claimState } = usePresence(id);
  useBrightScreen();
  const key = useMemo(() => fromBase64Url(kit.live_key), [kit.live_key]);
  const token = useMemo(() => fromBase64Url(kit.qr_token), [kit.qr_token]);
  const number = liveNumber(key, step);
  const pinned = changesAt !== (step + 1) * STEP_SECONDS;

  const finished = claimState !== null && claimState !== 'reserved';
  useEffect(() => {
    if (finished) refresh();
  }, [finished, refresh]);

  const square = Math.max(220, Math.min(300, width - space.gutter * 2, height - 380));
  return (
    <Screen flush title={t('show.title')}>
      <LiveNumber
        code={number}
        secondsLeft={secondsLeft}
        totalSeconds={pinned ? STEP_SECONDS * 2 : STEP_SECONDS}
      />
      {offline ? <Banner kind="urgent" icon="offline" text={t('show.offline')} /> : null}
      {tapAllowed ? null : <Banner kind="urgent" text={t('show.wrongTap')} />}
      <View style={styles.square}>
        <QrSquare text={qrText(token, key, step)} size={square} label={t('finish.scan')} />
      </View>
      <View style={styles.words}>
        <Txt align="center" color={colors.inkSoft}>
          {t('show.hint')}
        </Txt>
        <Txt variant="bodyBold" align="center">
          {`${t('claim.pickupCode')}: ${digits(`${kit.pickup_code.slice(0, 3)} ${kit.pickup_code.slice(3)}`)}`}
        </Txt>
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  square: { alignItems: 'center', paddingTop: space.md },
  words: { paddingHorizontal: space.gutter, paddingTop: space.sm, gap: space.xs },
});
