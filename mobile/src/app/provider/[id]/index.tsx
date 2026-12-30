import { router, useLocalSearchParams } from 'expo-router';
import { StyleSheet, View } from 'react-native';
import { useFeed, useProvider } from '@/api/queries';
import type { Provider } from '@/api/types';
import { Button } from '@/components/Button';
import { Empty } from '@/components/Empty';
import { Facts } from '@/components/Facts';
import { FoodPhoto } from '@/components/FoodPhoto';
import { Loading } from '@/components/Loading';
import { OfferRow } from '@/components/OfferRow';
import { Screen } from '@/components/Screen';
import { SectionTitle } from '@/components/SectionTitle';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { areaName } from '@/lib/describe';
import { callPhone, openDirections } from '@/lib/openOutside';
import { useNow } from '@/lib/useNow';
import { phoneText } from '@/lib/validate';
import { parts } from '@/looks/parts';
import { GovernorateScope } from '@/theme/ThemeProvider';
import { space } from '@/theme/tokens';

/** A shop as everyone sees it; for the people who work in it, also the way to run it. */
export default function ProviderScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useI18n();
  const shop = useProvider(id);
  if (!shop.data) {
    return (
      <Screen title={t('me.shops')}>
        <Loading error={shop.error} onRetry={() => void shop.refetch()} />
      </Screen>
    );
  }
  return (
    <GovernorateScope code={shop.data.governorate}>
      <Shop shop={shop.data} />
    </GovernorateScope>
  );
}

function Shop({ shop }: { shop: Provider }) {
  const i18n = useI18n();
  const { t, number, digits, date, count } = i18n;
  const now = useNow();
  const name = shop.name ?? t('common.home', { area: areaName(shop.area, i18n) });
  const offers = useFeed({ provider_id: shop.id, governorate: shop.governorate });
  const { phone } = shop;
  return (
    <Screen flush title={name} onRefresh={() => void offers.refetch()} refreshing={offers.isRefetching}>
      {shop.photo ? (
        <FoodPhoto image={shop.photo} category="other_food" width="w640" style={styles.photo} />
      ) : null}
      <parts.PatternBand />
      <View style={styles.body}>
        <Facts
          facts={[
            { label: t('shop.kind'), value: t(`kind.${shop.kind}`) },
            {
              label: t('listing.where'),
              value: [areaName(shop.area, i18n), shop.address_note].filter(Boolean).join('، '),
            },
            { label: t('me.handovers'), value: number(shop.handovers_count) },
            { label: t('shop.since'), value: date(shop.member_since.slice(0, 10)) },
            phone !== null && { label: t('shop.phone'), value: digits(phoneText(phone)) },
          ]}
        />
        <View style={styles.pair}>
          <View style={styles.half}>
            <Button
              kind="secondary"
              icon="directions"
              label={t('listing.directions')}
              onPress={() => openDirections(shop.location, name)}
            />
          </View>
          {phone ? (
            <View style={styles.half}>
              <Button
                kind="secondary"
                icon="phone"
                label={t('listing.call')}
                onPress={() => callPhone(phone)}
              />
            </View>
          ) : null}
        </View>
        {shop.my_role ? (
          <Button
            icon="give"
            label={t('tab.give')}
            onPress={() => router.push({ pathname: '/post', params: { provider: shop.id } })}
          />
        ) : null}
        {shop.my_role ? (
          <Button
            kind="secondary"
            icon="me"
            label={t('shop.staff')}
            onPress={() => router.push({ pathname: '/provider/[id]/staff', params: { id: shop.id } })}
          />
        ) : null}
        {shop.my_role === 'owner' ? (
          <Button
            kind="secondary"
            icon="shop"
            label={t('shop.edit')}
            onPress={() => router.push({ pathname: '/provider/[id]/edit', params: { id: shop.id } })}
          />
        ) : null}
      </View>
      <SectionTitle text={t('shop.offers', { name })} />
      {offers.cards.map((card, index) => (
        <OfferRow
          key={card.id}
          card={card}
          index={index}
          now={now}
          onPress={(id) => router.push({ pathname: '/listing/[id]', params: { id } })}
        />
      ))}
      {offers.hasNextPage ? (
        <Button
          kind="quiet"
          label={t('control.more')}
          busy={offers.isFetchingNextPage}
          onPress={() => void offers.fetchNextPage()}
        />
      ) : null}
      {offers.cards.length > 0 ? (
        <Txt variant="meta" align="center" style={styles.end}>
          {count('map.offers', offers.cards.length)}
        </Txt>
      ) : offers.isSuccess ? (
        <Empty title={t('feed.empty.title')} body={t('shop.noOffers')} />
      ) : (
        <Loading error={offers.error} onRetry={() => void offers.refetch()} />
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  photo: { width: '100%', height: 150 },
  body: { padding: space.gutter, gap: space.md },
  pair: { flexDirection: 'row', gap: space.sm },
  half: { flex: 1, minWidth: 0 },
  end: { paddingVertical: space.md },
});
