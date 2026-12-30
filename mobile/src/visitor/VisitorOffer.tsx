import { router } from 'expo-router';
import { StyleSheet, useWindowDimensions, View } from 'react-native';
import { ApiError } from '@/api/client';
import { useTeaser } from '@/api/queries';
import type { Teaser, Uuid } from '@/api/types';
import { Button } from '@/components/Button';
import { Empty } from '@/components/Empty';
import { Facts } from '@/components/Facts';
import { FoodPhoto } from '@/components/FoodPhoto';
import { Loading } from '@/components/Loading';
import { Screen } from '@/components/Screen';
import { DiscountTag, SakbehTag } from '@/components/Tag';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { areaName } from '@/lib/describe';
import { useNow } from '@/lib/useNow';
import { parts } from '@/looks/parts';
import { GovernorateScope, useTheme } from '@/theme/ThemeProvider';
import { space } from '@/theme/tokens';
import { useColumn } from '@/theme/wide';
import { signInForOffer } from './signInFor';

/** One offer behind a link that somebody sent, before signing in. */
export function VisitorOffer({ id }: { id: Uuid }) {
  const { t } = useI18n();
  const teaser = useTeaser(id);
  if (teaser.data) {
    return (
      <GovernorateScope code={teaser.data.governorate}>
        <Offer teaser={teaser.data} />
      </GovernorateScope>
    );
  }
  const gone = teaser.error instanceof ApiError && teaser.error.status === 404;
  return (
    <Screen title={t('listing.title')} flush>
      {gone ? (
        <Empty
          title={t('visitor.gone.title')}
          body={t('visitor.gone.body')}
          action={{ label: t('visitor.others'), onPress: () => router.replace('/') }}
        />
      ) : (
        <Loading error={teaser.error} onRetry={() => void teaser.refetch()} />
      )}
    </Screen>
  );
}

function Offer({ teaser }: { teaser: Teaser }) {
  const i18n = useI18n();
  const { t } = i18n;
  const { colors } = useTheme();
  const now = useNow();
  const width = useColumn();
  const { height } = useWindowDimensions();
  const free = teaser.offer_type === 'free';
  const share = teaser.image ? 0.4 : 0.24;
  return (
    <Screen
      flush
      title={t('listing.title')}
      dock={<Button icon="lock" label={t('visitor.enter')} onPress={() => signInForOffer(teaser.id)} />}
    >
      <FoodPhoto
        image={teaser.image}
        category={teaser.category}
        width="w640"
        style={{ width, height: Math.round(Math.min(320, width * 0.62, height * share)) }}
      />
      <parts.PatternBand height={20} />
      <View style={styles.body}>
        <Txt variant="title" role="heading">
          {teaser.title}
        </Txt>
        <View style={styles.price}>
          {free ? (
            <>
              <SakbehTag />
              <Txt color={colors.inkSoft}>{t('offers.noMoney')}</Txt>
            </>
          ) : (
            <>
              {teaser.discount_percent ? <DiscountTag percent={teaser.discount_percent} /> : null}
              <Txt color={colors.inkSoft}>{t('visitor.price')}</Txt>
            </>
          )}
        </View>
        <Facts
          facts={[
            { label: t('listing.where'), value: areaName(teaser.area, i18n) },
            ...(teaser.expiry_date
              ? [{ label: t('listing.expiry'), value: i18n.date(teaser.expiry_date) }]
              : []),
            { label: t('listing.pickup'), value: i18n.until(new Date(teaser.pickup_end), now) },
            { label: t('offers.category'), value: t(`category.${teaser.category}`) },
          ]}
        />
        <Txt color={colors.inkSoft}>{t('visitor.why')}</Txt>
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  body: { padding: space.gutter, gap: space.md },
  price: { flexDirection: 'row', alignItems: 'center', gap: space.md, flexWrap: 'wrap' },
});
