import { router } from 'expo-router';
import { useState } from 'react';
import { ActivityIndicator, RefreshControl, StyleSheet, View } from 'react-native';
import Animated, { useAnimatedScrollHandler, useSharedValue } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { isOffline } from '@/api/client';
import { useFeed, useGovernorates } from '@/api/queries';
import type { Card, FeedFilters } from '@/api/types';
import { Banner } from '@/components/Banner';
import { Beside } from '@/components/Beside';
import { Chips } from '@/components/Choice';
import { Empty } from '@/components/Empty';
import { HomeHeader } from '@/components/HomeHeader';
import { Loading } from '@/components/Loading';
import { OfferRow } from '@/components/OfferRow';
import { SectionTitle } from '@/components/SectionTitle';
import { useI18n } from '@/i18n';
import { useNow } from '@/lib/useNow';
import { OfferMap } from '@/map/OfferMap';
import { usePosition } from '@/state/position';
import { usePreferences } from '@/state/preferences';
import { useUser } from '@/state/session';
import { useTheme } from '@/theme/ThemeProvider';
import { useHomeSize } from '@/theme/homeSize';
import { border, space } from '@/theme/tokens';
import { useWide } from '@/theme/wide';
import { VisitorHome } from '@/visitor/VisitorHome';

type Kind = 'all' | 'free' | 'sale';
/** What "around you" means. Farther offers follow under their own heading, so the list never ends early. */
const AROUND_KM = 10;
const openListing = (id: string) => router.push({ pathname: '/listing/[id]', params: { id } });

export default function HomeScreen() {
  return useUser() ? <Near /> : <VisitorHome />;
}

function Near() {
  const wide = useWide();
  const { colors, accent } = useTheme();
  const i18n = useI18n();
  const { t, count } = i18n;
  const { top } = useSafeAreaInsets();
  const head = useHomeSize();
  const now = useNow();
  const governorate = usePreferences((s) => s.governorate);
  const { at, coverage } = usePosition();
  const [kind, setKind] = useState<Kind>('all');
  const offset = useSharedValue(0);
  const onScroll = useAnimatedScrollHandler((event) => offset.set(event.contentOffset.y));

  // Distances only make sense in the governorate the user stands in.
  const near = at && coverage?.governorate === governorate ? at : null;
  const filters: FeedFilters = {
    ...(near ? { ...near, radius_km: AROUND_KM } : { governorate }),
    offer_type: kind === 'all' ? undefined : kind,
  };
  const feed = useFeed(filters);
  const total = useGovernorates()?.find((item) => item.code === governorate)?.active_count;

  const { summary } = feed;
  const farther = feed.cards.findIndex((card) => card.within_radius === false);
  const around = summary
    ? summary.capped
      ? t('offers.aroundMany', { n: 99 })
      : count('offers.around', summary.count)
    : null;
  const line =
    summary && around
      ? summary.closing_soon
        ? t('offers.summary', { around, closing: count('offers.closingSoon', summary.closing_soon) })
        : around
      : total !== undefined
        ? count('map.offers', total)
        : '';

  const offline = feed.isError && isOffline(feed.error);
  return (
    <Beside map={() => <OfferMap filters={{ offer_type: filters.offer_type }} />}>
      <View style={[styles.screen, { backgroundColor: colors.ground }]}>
        <HomeHeader
          summary={line}
          offset={offset}
          onPlace={() => router.push('/place')}
          actions={[
            { icon: 'search', label: t('offers.search'), onPress: () => router.push('/search') },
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
        <Animated.FlatList<Card>
          data={feed.cards}
          keyExtractor={(card) => card.id}
          renderItem={({ item, index }) => (
            <>
              {index === farther ? (
                <SectionTitle text={t('feed.farther', { distance: i18n.distance(AROUND_KM * 1000) })} />
              ) : null}
              <OfferRow card={item} index={index} now={now} onPress={openListing} />
            </>
          )}
          onScroll={onScroll}
          scrollEventThrottle={16}
          contentContainerStyle={{ paddingTop: top + head.open + head.filters, paddingBottom: space.xl }}
          scrollIndicatorInsets={{ top: head.open + head.filters }}
          initialNumToRender={6}
          windowSize={7}
          onEndReachedThreshold={1}
          onEndReached={() => {
            if (feed.hasNextPage && !feed.isFetchingNextPage) void feed.fetchNextPage();
          }}
          refreshControl={
            <RefreshControl
              refreshing={feed.isRefetching && !feed.isFetchingNextPage && !feed.isPlaceholderData}
              onRefresh={() => void feed.refetch()}
              progressViewOffset={top + head.open + head.filters}
              tintColor={accent}
              colors={[accent]}
            />
          }
          ListHeaderComponent={
            offline && feed.cards.length > 0 ? (
              <Banner
                icon="offline"
                kind="urgent"
                text={t('common.savedAt', { time: i18n.moment(new Date(feed.updatedAt), now) })}
              />
            ) : undefined
          }
          ListEmptyComponent={
            feed.isSuccess ? (
              <Empty
                title={t('feed.empty.title')}
                body={t('feed.empty.body')}
                action={{ label: t('post.title'), onPress: () => router.push('/post') }}
              />
            ) : (
              <Loading text={t('feed.updating')} error={feed.error} onRetry={() => void feed.refetch()} />
            )
          }
          ListFooterComponent={feed.isFetchingNextPage ? <ActivityIndicator color={accent} /> : undefined}
        />
      </View>
    </Beside>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1 },
  filters: { paddingHorizontal: space.gutter, borderBottomWidth: border.hairline },
});
