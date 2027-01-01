import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { ActivityIndicator, FlatList, StyleSheet, View } from 'react-native';
import { isOffline } from '@/api/client';
import { useFeed } from '@/api/queries';
import { CATEGORIES, type Card, type Category, type FeedFilters, type OfferType } from '@/api/types';
import { Banner } from '@/components/Banner';
import { Beside } from '@/components/Beside';
import { Chips, Segmented } from '@/components/Choice';
import { Empty } from '@/components/Empty';
import { Field } from '@/components/Field';
import { Icon } from '@/components/Icon';
import { Loading } from '@/components/Loading';
import { OfferRow } from '@/components/OfferRow';
import { Toggle } from '@/components/Options';
import { Press } from '@/components/Press';
import { Screen } from '@/components/Screen';
import { Sheet } from '@/components/Sheet';
import { SignInFirst } from '@/components/SignInFirst';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { useNow } from '@/lib/useNow';
import { useSettled } from '@/lib/useSettled';
import { OfferMap } from '@/map/OfferMap';
import { usePosition } from '@/state/position';
import { usePreferences } from '@/state/preferences';
import { useUser } from '@/state/session';
import { useTheme } from '@/theme/ThemeProvider';
import { border, radius, size, space } from '@/theme/tokens';
import { useWide } from '@/theme/wide';
import { VisitorMap } from '@/visitor/VisitorMap';

type Kind = 'all' | OfferType;
type Sort = NonNullable<FeedFilters['sort']>;

/** Everything around me by name, sort of food and distance, as a list or on the map; on a wide window as both. */
export default function SearchScreen() {
  const start = useLocalSearchParams<{ view?: string }>();
  const member = useUser() !== null;
  if (member) return <Search start={start.view === 'map' ? 'map' : 'list'} />;
  return <VisitorSearch map={start.view === 'map'} />;
}

/** Where there is something is for everybody; what exactly, by name and distance, is for members. */
function VisitorSearch({ map }: { map: boolean }) {
  const { t } = useI18n();
  return (
    <Screen flush title={t(map ? 'map.title' : 'offers.search')} scroll={!map}>
      {map ? (
        <VisitorMap onChosen={() => router.dismissTo('/')} />
      ) : (
        <SignInFirst title="offers.search" body="visitor.why" next="/search" />
      )}
    </Screen>
  );
}

function Search({ start }: { start: 'list' | 'map' }) {
  const i18n = useI18n();
  const { t } = i18n;
  const { colors, accent } = useTheme();
  const wide = useWide();
  const [chosenView, setView] = useState(start);
  const view = wide ? 'list' : chosenView;
  const [typed, setTyped] = useState('');
  const [kind, setKind] = useState<Kind>('all');
  const [category, setCategory] = useState<Category | 'all'>('all');
  const near = usePosition((s) => s.at);
  const [sort, setSort] = useState<Sort | null>(null);
  const [verified, setVerified] = useState(false);
  const [open, setOpen] = useState(false);

  const words = useSettled(typed.trim());
  const narrow = {
    offer_type: kind === 'all' ? undefined : kind,
    category: category === 'all' ? undefined : category,
    // The API needs two letters to search.
    q: words.length >= 2 ? words : undefined,
    verified: verified ? (true as const) : undefined,
  };
  const order = sort ?? (near ? 'nearest' : 'ending_soon');
  const chosen = i18n.list([
    category !== 'all' && t(`category.${category}`),
    verified && t('offers.verified'),
  ]);

  return (
    <Screen
      flush
      wall
      scroll={false}
      title={t('offers.search')}
      action={
        wide ? null : (
          <Segmented
            iconOnly
            label={t('offers.view')}
            value={view}
            onChange={setView}
            options={[
              { value: 'list', label: t('offers.listView'), icon: 'near' },
              { value: 'map', label: t('offers.mapView'), icon: 'map' },
            ]}
          />
        )
      }
    >
      <Beside map={() => <OfferMap filters={narrow} />}>
        <View style={[styles.top, { borderColor: colors.line }]}>
          <Field
            hideLabel
            icon="search"
            label={t('offers.search')}
            placeholder={t('offers.searchHint')}
            value={typed}
            onChangeText={setTyped}
            returnKeyType="search"
            autoCorrect={false}
          />
          <View style={styles.filters}>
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
            <Press
              onPress={() => setOpen(true)}
              style={[
                styles.more,
                { borderColor: chosen ? accent : colors.control, backgroundColor: colors.raised },
              ]}
              pressedStyle={{ backgroundColor: colors.pressed }}
            >
              <Txt
                variant="bodyBold"
                color={chosen ? accent : colors.ink}
                numberOfLines={1}
                style={styles.chosen}
              >
                {chosen || t('offers.category')}
              </Txt>
              <Icon name="down" size={14} color={chosen ? accent : colors.ink} />
            </Press>
          </View>
        </View>
        {view === 'map' ? (
          <OfferMap filters={narrow} />
        ) : (
          <Results filters={{ ...narrow, sort: order }} searching={narrow.q !== undefined} />
        )}
      </Beside>
      <Sheet open={open} title={t('offers.category')} onClose={() => setOpen(false)}>
        <Chips
          label={t('offers.category')}
          value={category}
          onChange={(value) => {
            setCategory(value);
            setOpen(false);
          }}
          options={[
            { value: 'all', label: t('offers.all') },
            ...CATEGORIES.map((value) => ({ value, label: t(`category.${value}`) })),
          ]}
        />
        <Toggle
          label={t('offers.verified')}
          hint={t('offers.verifiedHint')}
          value={verified}
          onChange={(on) => {
            setVerified(on);
            setOpen(false);
          }}
        />
        {view === 'list' ? (
          <>
            <Txt variant="heading" role="heading">
              {t('offers.sort')}
            </Txt>
            <Chips
              label={t('offers.sort')}
              value={order}
              onChange={(value) => {
                setSort(value);
                setOpen(false);
              }}
              options={(near
                ? (['nearest', 'ending_soon', 'newest', 'discount'] as const)
                : (['ending_soon', 'newest'] as const)
              ).map((value) => ({ value, label: t(`sort.${value}`) }))}
            />
          </>
        ) : null}
      </Sheet>
    </Screen>
  );
}

const openListing = (id: string) => router.push({ pathname: '/listing/[id]', params: { id } });

function Results({ filters, searching }: { filters: FeedFilters; searching: boolean }) {
  const i18n = useI18n();
  const { t } = i18n;
  const { accent } = useTheme();
  const now = useNow();
  const governorate = usePreferences((s) => s.governorate);
  const near = usePosition((s) => s.at);
  const feed = useFeed({ ...(near ?? { governorate }), ...filters });
  const offline = feed.isError && isOffline(feed.error);
  return (
    <FlatList<Card>
      data={feed.cards}
      keyExtractor={(card) => card.id}
      keyboardShouldPersistTaps="handled"
      keyboardDismissMode="on-drag"
      renderItem={({ item, index }) => <OfferRow card={item} index={index} now={now} onPress={openListing} />}
      contentContainerStyle={styles.list}
      initialNumToRender={5}
      windowSize={7}
      onEndReachedThreshold={1}
      onEndReached={() => {
        if (feed.hasNextPage && !feed.isFetchingNextPage) void feed.fetchNextPage();
      }}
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
            title={t(searching ? 'feed.emptySearch.title' : 'feed.empty.title')}
            body={t(searching ? 'feed.emptySearch.body' : 'feed.empty.body')}
          />
        ) : (
          <Loading text={t('feed.updating')} error={feed.error} onRetry={() => void feed.refetch()} />
        )
      }
      ListFooterComponent={feed.isFetchingNextPage ? <ActivityIndicator color={accent} /> : undefined}
    />
  );
}

const styles = StyleSheet.create({
  top: { paddingHorizontal: space.gutter, paddingTop: space.sm, borderBottomWidth: border.hairline },
  filters: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: space.sm },
  more: {
    minHeight: size.touch,
    flexShrink: 1,
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.xs,
    marginVertical: space.xs,
    paddingHorizontal: space.sm,
    borderWidth: border.control,
    borderRadius: radius.control,
  },
  chosen: { flexShrink: 1 },
  list: { paddingBottom: space.xl },
});
