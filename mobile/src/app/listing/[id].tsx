import { useMutation } from '@tanstack/react-query';
import { router, useLocalSearchParams, type Href } from 'expo-router';
import { useRef, useState } from 'react';
import { ScrollView, StyleSheet, useWindowDimensions, View } from 'react-native';
import { ApiError, isOffline } from '@/api/client';
import { api } from '@/api/endpoints';
import { openedConversation, putClaim, useListing } from '@/api/queries';
import type { Listing } from '@/api/types';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { ErrorNote } from '@/components/ErrorNote';
import { Facts } from '@/components/Facts';
import { FoodPhoto } from '@/components/FoodPhoto';
import { Loading } from '@/components/Loading';
import { parts } from '@/looks/parts';
import { Screen } from '@/components/Screen';
import { Stepper } from '@/components/Stepper';
import { DiscountTag, SakbehTag } from '@/components/Tag';
import { courseState } from '@/components/timeCourse';
import { TrustLine } from '@/components/TrustLine';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { addressText } from '@/lib/address';
import { errorText } from '@/i18n/errors';
import { daysUntil } from '@/i18n/format';
import { areaName, expiryIsNear, giverName, isHome } from '@/lib/describe';
import { newId } from '@/lib/ids';
import { callPhone, openDirections } from '@/lib/openOutside';
import { requireAccount } from '@/lib/requireAccount';
import { useNow } from '@/lib/useNow';
import { usePosition } from '@/state/position';
import { useUser } from '@/state/session';
import { GovernorateScope, useTheme } from '@/theme/ThemeProvider';
import { space } from '@/theme/tokens';
import { useColumn } from '@/theme/wide';
import { VisitorOffer } from '@/visitor/VisitorOffer';

export default function ListingScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  return useUser() ? <Member id={id} /> : <VisitorOffer id={id} />;
}

function Member({ id }: { id: string }) {
  const { t } = useI18n();
  const at = usePosition((s) => s.at);
  const query = useListing(id, at ?? undefined);
  if (!query.data) {
    return (
      <Screen flush title={t('listing.title')}>
        <Loading error={query.error} onRetry={() => void query.refetch()} />
      </Screen>
    );
  }
  return (
    <GovernorateScope code={query.data.governorate}>
      <Offer listing={query.data} refresh={() => void query.refetch()} refreshing={query.isRefetching} />
    </GovernorateScope>
  );
}

function Offer({
  listing,
  refresh,
  refreshing,
}: {
  listing: Listing;
  refresh: () => void;
  refreshing: boolean;
}) {
  const i18n = useI18n();
  const { t, price, count, moment, date } = i18n;
  const { colors, accent } = useTheme();
  const now = useNow();
  const free = listing.offer_type === 'free';
  const home = isHome(listing.provider.kind);
  const kind = t(`kind.${listing.provider.kind}`);
  const start = new Date(listing.pickup_start);
  const end = new Date(listing.pickup_end);
  const course = courseState(start, end, now);
  const place = giverName(listing, i18n);
  const area = areaName(listing.area, i18n);
  const address = addressText(listing.address, listing.address_note, i18n);
  const distance =
    listing.distance_m === null ? null : i18n.distance(listing.distance_m, !listing.location_exact);
  const expired = listing.expiry_date !== null && daysUntil(listing.expiry_date, now) < 0;

  return (
    <Screen
      flush
      title={t('listing.title')}
      onRefresh={refresh}
      refreshing={refreshing}
      dock={<Reserve listing={listing} now={now} />}
    >
      <Photos listing={listing} />
      <parts.PatternBand height={20} />
      <View style={styles.body}>
        {listing.expiry_date && listing.expiry_class ? (
          <Txt variant="heading" color={expired || expiryIsNear(listing, now) ? colors.urgent : colors.ink}>
            {t(`listing.${listing.expiry_class}`, { date: date(listing.expiry_date) })}
          </Txt>
        ) : null}
        {expired && listing.expiry_class === 'best_before' && listing.expiry_date ? (
          <Banner kind="urgent" text={t('listing.best_before.passed', { date: date(listing.expiry_date) })} />
        ) : null}
        <Txt variant="title" role="heading">
          {listing.title}
        </Txt>
        {free ? (
          <View style={styles.price}>
            <SakbehTag />
            <Txt color={colors.inkSoft}>{t('offers.noMoney')}</Txt>
          </View>
        ) : (
          <View style={styles.price}>
            <Txt variant="priceHero" color={accent}>
              {price(Number(listing.price))}
            </Txt>
            <Txt strike color={colors.inkSoft}>
              {i18n.number(Number(listing.original_price))}
            </Txt>
            {listing.discount_percent ? <DiscountTag percent={listing.discount_percent} /> : null}
          </View>
        )}
        {listing.status === 'active' ? (
          <parts.TimeLeft wide {...course} text={i18n.until(end, now)} />
        ) : (
          <Banner kind="urgent" text={t(`status.${listing.status}`)} />
        )}

        <Facts
          facts={[
            {
              label: t('listing.giver'),
              value: (
                <>
                  <Txt variant="bodyBold">{i18n.list([place.includes(kind) ? null : kind, place])}</Txt>
                  <TrustLine trust={listing.trust} />
                </>
              ),
            },
            {
              label: t('listing.where'),
              value: i18n.list([home ? t('common.home', { area }) : area, distance]),
            },
            {
              label: t('listing.pickup'),
              value: i18n.range(start, end, now),
            },
            {
              label: t('listing.quantity'),
              value: i18n.list([
                t('offers.left', { n: listing.quantity_available }),
                listing.unit_label,
                listing.feeds_people ? count('listing.feeds', listing.feeds_people) : null,
                free ? t('listing.onePerPerson') : null,
                listing.max_per_person ? t('listing.maxPerPerson', { n: listing.max_per_person }) : null,
              ]),
            },
            {
              label: t('listing.contains'),
              value: listing.contains.length
                ? i18n.list(listing.contains.map((item) => t(`contains.${item}`)))
                : t('listing.containsUnknown'),
            },
            listing.cooked_at !== null && {
              label: t('listing.cookedAt'),
              value: moment(new Date(listing.cooked_at), now),
            },
            listing.storage_note !== null && { label: t('listing.storage'), value: listing.storage_note },
            address !== '' && { label: t('claim.address'), value: address },
          ]}
        />
        {listing.description ? <Txt>{listing.description}</Txt> : null}
        <Banner text={t('listing.look')} />

        {home || listing.is_mine ? null : <ContactShop listing={listing} />}
        {listing.is_mine ? null : (
          <Button
            kind="quiet"
            label={t('listing.report')}
            onPress={() =>
              requireAccount(`/listing/${listing.id}`, () =>
                router.push({ pathname: '/report', params: { listing: listing.id } }),
              )
            }
          />
        )}
      </View>
    </Screen>
  );
}

function Photos({ listing }: { listing: Listing }) {
  const { height } = useWindowDimensions();
  const width = useColumn();
  // A photo earns the space; a drawing does not. On a small phone the facts must show without scrolling.
  const share = listing.images.length ? 0.36 : 0.22;
  const frame = { width, height: Math.round(Math.min(300, width * 0.62, height * share)) };
  if (listing.images.length < 2) {
    return (
      <FoodPhoto image={listing.images[0] ?? null} category={listing.category} width="w640" style={frame} />
    );
  }
  return (
    <ScrollView horizontal pagingEnabled showsHorizontalScrollIndicator={false}>
      {listing.images.map((image) => (
        <FoodPhoto key={image.id} image={image} category={listing.category} width="w640" style={frame} />
      ))}
    </ScrollView>
  );
}

function ContactShop({ listing }: { listing: Listing }) {
  const i18n = useI18n();
  const { t } = i18n;
  const chat = useMutation({
    mutationFn: () => api.openConversation({ listing_id: listing.id }),
    onSuccess: (conversation) => {
      openedConversation(conversation);
      router.push({ pathname: '/chat/[id]', params: { id: conversation.id } });
    },
  });
  const { phone } = listing;
  return (
    <>
      <View style={styles.actions}>
        <View style={styles.action}>
          <Button
            kind="secondary"
            icon="directions"
            label={t('listing.directions')}
            onPress={() => openDirections(listing.location, giverName(listing, i18n))}
          />
        </View>
        {phone ? (
          <View style={styles.action}>
            <Button
              kind="secondary"
              icon="phone"
              label={t('listing.call')}
              onPress={() => callPhone(phone)}
            />
          </View>
        ) : null}
      </View>
      <ErrorNote error={chat.error} />
      <Button
        kind="secondary"
        icon="chat"
        label={t('listing.message')}
        busy={chat.isPending}
        onPress={() => requireAccount(`/listing/${listing.id}`, () => chat.mutate())}
      />
      <Button
        kind="quiet"
        label={t('shop.offers', { name: listing.provider.name ?? '' })}
        onPress={() => router.push({ pathname: '/provider/[id]', params: { id: listing.provider.id } })}
      />
    </>
  );
}

/** The one act of this screen, or the reason it is not possible now. */
function Reserve({ listing, now }: { listing: Listing; now: Date }) {
  const i18n = useI18n();
  const { t, price, until } = i18n;
  const { colors } = useTheme();
  const [quantity, setQuantity] = useState(1);
  // The same press, repeated after a lost answer, must not reserve twice.
  const key = useRef<string | null>(null);
  const claim = useMutation({
    mutationFn: () => api.claim(listing.id, quantity, (key.current ??= newId())),
    onSuccess: (made) => {
      putClaim(made);
      router.push({ pathname: '/claim/[id]', params: { id: made.id } });
    },
    onError: (error) => {
      if (!isOffline(error)) key.current = null;
    },
  });
  const here: Href = `/listing/${listing.id}`;
  const free = listing.offer_type === 'free';
  const mine = listing.my_claim;

  if (listing.is_mine) {
    return (
      <Button
        label={t('listing.isMine')}
        onPress={() => router.push({ pathname: '/offer/[id]', params: { id: listing.id } })}
      />
    );
  }
  if (
    mine &&
    (mine.state === 'awaiting_giver' || mine.state === 'reserved' || (free && mine.state === 'completed'))
  ) {
    return (
      <Button
        icon="dates"
        label={t('listing.goToClaim')}
        onPress={() => router.push({ pathname: '/claim/[id]', params: { id: mine.id } })}
      />
    );
  }
  const block = listing.claim_block;
  if (block) {
    const text = errorText(i18n, new ApiError(409, block.code, '', { until: block.until, max: 3 }), now);
    return <Banner kind="urgent" text={text} />;
  }
  if (listing.status !== 'active') return <Banner kind="urgent" text={t(`status.${listing.status}`)} />;

  const most = Math.min(listing.quantity_available, listing.max_per_person ?? Infinity);
  const holdEnds = new Date(
    Math.min(
      Date.parse(listing.pickup_end),
      Math.max(now.getTime(), Date.parse(listing.pickup_start)) + (listing.hold_minutes ?? 24 * 60) * 60_000,
    ),
  );
  const terms = listing.auto_accept
    ? t('listing.note.hold', { until: until(holdEnds, now) })
    : t('listing.note.accept');
  // Beside a counter the button is too narrow for a second line.
  const counted = !free && most > 1;
  return (
    <>
      {claim.error ? (
        isOffline(claim.error) ? (
          <Banner kind="error" icon="offline" text={t('error.CLAIM_OFFLINE')} />
        ) : (
          <ErrorNote error={claim.error} />
        )
      ) : null}
      <View style={styles.reserve}>
        {counted ? (
          <Stepper label={t('listing.quantity')} value={quantity} max={most} onChange={setQuantity} />
        ) : null}
        <View style={styles.action}>
          <Button
            reserves
            icon="lock"
            busy={claim.isPending}
            label={
              free
                ? t('listing.reserveFree')
                : quantity > 1
                  ? price(Number(listing.price) * quantity)
                  : t('listing.reserve')
            }
            note={counted ? undefined : terms}
            onPress={() => requireAccount(here, () => claim.mutate())}
          />
        </View>
      </View>
      {free ? null : (
        <Txt variant="meta" color={colors.inkSoft} align="center">
          {counted ? `${terms}. ${t('listing.cash')}` : t('listing.cash')}
        </Txt>
      )}
    </>
  );
}

const styles = StyleSheet.create({
  body: { padding: space.gutter, gap: space.md },
  price: { flexDirection: 'row', alignItems: 'center', gap: space.md, flexWrap: 'wrap' },
  actions: { flexDirection: 'row', gap: space.sm },
  action: { flex: 1, minWidth: 0 },
  reserve: { flexDirection: 'row', gap: space.sm },
});
