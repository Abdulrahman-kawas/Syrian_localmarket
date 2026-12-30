import { router } from 'expo-router';
import { useState } from 'react';
import { RefreshControl, StyleSheet, View } from 'react-native';
import Animated, { useAnimatedScrollHandler, useSharedValue } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { isOffline } from '@/api/client';
import { usePublicMap, useTeasers } from '@/api/queries';
import type { OfferType, Teaser } from '@/api/types';
import { Banner } from '@/components/Banner';
import { Beside } from '@/components/Beside';
import { Button } from '@/components/Button';
import { Chips } from '@/components/Choice';
import { Empty } from '@/components/Empty';
import { HomeHeader } from '@/components/HomeHeader';
import { Loading } from '@/components/Loading';
import { Txt } from '@/components/Txt';
import { Wordmark } from '@/components/Wordmark';
import { useI18n } from '@/i18n';
import { useNow } from '@/lib/useNow';
import { usePreferences } from '@/state/preferences';
import { useHomeSize } from '@/theme/homeSize';
import { useTheme } from '@/theme/ThemeProvider';
import { border, space } from '@/theme/tokens';
import { useWide } from '@/theme/wide';
import { signInFor, signInForOffer } from './signInFor';
import { TeaserRow } from './TeaserRow';
import { VisitorMap } from './VisitorMap';

type Kind = 'all' | OfferType;

/** Home for somebody without an account: what there is in a governorate. Every offer leads to the sign-in. */
export function VisitorHome() {
  const { t, count, moment } = useI18n();
  const { colors, accent } = useTheme();
  const { top } = useSafeAreaInsets();
  const head = useHomeSize();
  const wide = useWide();
  const now = useNow();
  const governorate = usePreferences((s) => s.governorate);
  const [kind, setKind] = useState<Kind>('all');
  const offset = useSharedValue(0);
  const onScroll = useAnimatedScrollHandler((event) => offset.set(event.contentOffset.y));
  const teasers = useTeasers({ governorate, offer_type: kind === 'all' ? undefined : kind });
  const here = usePublicMap().data?.items.find((item) => item.governorate === governorate);
  const items = teasers.data?.items ?? [];
  const more = (teasers.data?.total ?? 0) - items.length;
  const offline = teasers.isError && isOffline(teasers.error);
  return (
    <Beside map={() => <VisitorMap />}>
      <View style={[styles.screen, { backgroundColor: colors.ground }]}>
        <HomeHeader
          summary={here ? count('map.offers', here.offers) : ''}
          offset={offset}
          onPlace={() => router.push('/place')}
          actions={[
            { icon: 'search', label: t('offers.search'), onPress: () => signInFor('/search') },
            ...(wide
              ? []
              : [
                  {
                    icon: 'map' as const,
                    label: t('map.title'),
                    onPress: () => router.push({ pathname: '/search', params: { view: 'map' } }),
                  },
                ]),
          ]}
        >
          <View
            style={[
              styles.filters,
              { height: head.filters, backgroundColor: colors.ground, borderColor: colors.line },
            ]}
          >
            <Chips
              label={t('offers.filter')}
              value={kind}
              onChange={setKind}
              options={[
                { value: 'all', label: t('offers.all') },
                { value: 'free', label: t('offers.sakbeh') },
                { value: 'sale', label: t('offers.sale') },
              ]}
            />
          </View>
        </HomeHeader>
        <Animated.FlatList<Teaser>
          data={items}
          keyExtractor={(teaser) => teaser.id}
          renderItem={({ item, index }) => (
            <TeaserRow teaser={item} index={index} now={now} onPress={signInForOffer} />
          )}
          onScroll={onScroll}
          scrollEventThrottle={16}
          contentContainerStyle={{ paddingTop: top + head.open + head.filters, paddingBottom: space.xl }}
          scrollIndicatorInsets={{ top: head.open + head.filters }}
          initialNumToRender={6}
          refreshControl={
            <RefreshControl
              refreshing={teasers.isRefetching && !teasers.isPlaceholderData}
              onRefresh={() => void teasers.refetch()}
              progressViewOffset={top + head.open + head.filters}
              tintColor={accent}
              colors={[accent]}
            />
          }
          ListHeaderComponent={
            <>
              <View style={styles.name}>
                <Wordmark height={44} />
              </View>
              {offline && items.length > 0 ? (
                <Banner
                  icon="offline"
                  kind="urgent"
                  text={t('common.savedAt', { time: moment(new Date(teasers.dataUpdatedAt), now) })}
                />
              ) : null}
            </>
          }
          ListEmptyComponent={
            teasers.isSuccess ? (
              <Empty
                title={t('feed.empty.title')}
                body={t('visitor.empty')}
                action={{ label: t('visitor.otherPlace'), onPress: () => router.push('/place') }}
              />
            ) : (
              <Loading
                text={t('feed.updating')}
                error={teasers.error}
                onRetry={() => void teasers.refetch()}
              />
            )
          }
          ListFooterComponent={
            items.length > 0 ? (
              <View style={styles.end}>
                {more > 0 ? (
                  <Txt variant="heading" align="center">
                    {teasers.data?.capped ? t('visitor.many') : count('visitor.more', more)}
                  </Txt>
                ) : null}
                <Txt align="center" color={colors.inkSoft}>
                  {t('visitor.why')}
                </Txt>
                <Button icon="lock" label={t('auth.login')} onPress={() => signInFor('/')} />
              </View>
            ) : undefined
          }
        />
      </View>
    </Beside>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1 },
  filters: { paddingHorizontal: space.gutter, borderBottomWidth: border.hairline },
  name: { alignItems: 'center', paddingVertical: space.md },
  end: { padding: space.gutter, gap: space.md },
});
