import { useMutation } from '@tanstack/react-query';
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { ApiError } from '@/api/client';
import { api } from '@/api/endpoints';
import { putListing, useClaims, useListing } from '@/api/queries';
import { queryClient } from '@/api/cache';
import type { Listing } from '@/api/types';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { ClaimRow } from '@/components/ClaimRow';
import { ErrorNote } from '@/components/ErrorNote';
import { FoodPhoto } from '@/components/FoodPhoto';
import { Loading } from '@/components/Loading';
import { parts } from '@/looks/parts';
import { Screen } from '@/components/Screen';
import { SectionTitle } from '@/components/SectionTitle';
import { Ask } from '@/components/Sheet';
import { Stepper } from '@/components/Stepper';
import { courseState } from '@/components/timeCourse';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { toTs } from '@/lib/clock';
import { useNow } from '@/lib/useNow';
import { useTheme } from '@/theme/ThemeProvider';
import { space } from '@/theme/tokens';

const HOUR = 60 * 60 * 1000;

/** The giver's own offer: who asked, how much is left, and the few things that can change. */
export default function OfferScreen() {
  const { id, just } = useLocalSearchParams<{ id: string; just?: string }>();
  const { t } = useI18n();
  const query = useListing(id);
  if (!query.data) {
    return (
      <Screen flush title={t('listing.isMine')}>
        <Loading error={query.error} onRetry={() => void query.refetch()} />
      </Screen>
    );
  }
  return <Manage listing={query.data} just={just === '1'} refresh={() => void query.refetch()} />;
}

function Manage({ listing, just, refresh }: { listing: Listing; just: boolean; refresh: () => void }) {
  const i18n = useI18n();
  const { t, price, until, count } = i18n;
  const { colors } = useTheme();
  const now = useNow();
  const claims = useClaims('giver', 'open').items.filter((claim) => claim.listing.id === listing.id);
  const [stock, setStock] = useState(listing.quantity_available);
  const [leaving, setLeaving] = useState(false);
  const end = new Date(listing.pickup_end);
  const course = courseState(new Date(listing.pickup_start), end, now);
  const live = listing.status === 'active' || listing.status === 'reserved' || listing.status === 'sold_out';

  const change = useMutation({
    mutationFn: (act: () => Promise<Listing>) => act(),
    onSuccess: (changed) => {
      putListing(changed);
      setStock(changed.quantity_available);
    },
  });
  const withdraw = useMutation({
    mutationFn: () => api.withdraw(listing.id, claims.length > 0),
    onSuccess: () => {
      for (const key of ['mine', 'feed', 'claims', 'listing'])
        void queryClient.invalidateQueries({ queryKey: [key] });
      router.dismissTo('/give');
    },
  });
  const hidden = withdraw.error instanceof ApiError ? Number(withdraw.error.details.count) || 0 : 0;

  return (
    <Screen flush title={t('listing.isMine')} onRefresh={refresh}>
      <FoodPhoto
        image={listing.images[0] ?? null}
        category={listing.category}
        width="w640"
        style={styles.photo}
      />
      <parts.PatternBand height={20} />
      <View style={styles.body}>
        {just ? <Banner kind="ok" text={t('post.published')} /> : null}
        <Txt variant="title" role="heading">
          {listing.title}
        </Txt>
        <Txt color={colors.inkSoft}>
          {i18n.list([
            listing.price === null ? t('offers.sakbeh') : price(Number(listing.price)),
            t('offers.left', { n: listing.quantity_available }),
          ])}
        </Txt>
        {live ? (
          <parts.TimeLeft wide {...course} text={until(end, now)} />
        ) : (
          <Banner kind="urgent" text={t(`status.${listing.status}`)} />
        )}
      </View>

      {claims.length > 0 ? (
        <>
          <SectionTitle text={t('mine.requests')} />
          {claims.map((claim, index) => (
            <ClaimRow
              key={claim.id}
              claim={claim}
              index={index}
              now={now}
              onPress={(id) => router.push({ pathname: '/claim/[id]', params: { id } })}
            />
          ))}
        </>
      ) : null}

      {live || listing.status === 'paused' ? (
        <View style={styles.body}>
          <ErrorNote error={change.error} />
          <View style={styles.stock}>
            <Txt variant="bodyBold" style={styles.half}>
              {t('mine.stock')}
            </Txt>
            <Stepper label={t('mine.stock')} value={stock} min={0} max={60_000} onChange={setStock} />
          </View>
          {stock === listing.quantity_available ? null : (
            <Button
              label={t('action.save')}
              busy={change.isPending}
              onPress={() => change.mutate(() => api.setStock(listing.id, stock))}
            />
          )}
          <View style={styles.pair}>
            <View style={styles.half}>
              <Button
                kind="secondary"
                label={t('mine.extend')}
                disabled={change.isPending}
                onPress={() =>
                  change.mutate(() =>
                    api.updateListing(listing.id, {
                      pickup_end: toTs(new Date(Math.max(end.getTime(), now.getTime()) + HOUR)),
                    }),
                  )
                }
              />
            </View>
            <View style={styles.half}>
              <Button
                kind="secondary"
                label={t(listing.status === 'paused' ? 'mine.resume' : 'mine.pause')}
                disabled={change.isPending}
                onPress={() =>
                  change.mutate(() =>
                    api.updateListing(listing.id, {
                      status: listing.status === 'paused' ? 'active' : 'paused',
                    }),
                  )
                }
              />
            </View>
          </View>
          <Button kind="danger" label={t('mine.withdraw')} onPress={() => setLeaving(true)} />
        </View>
      ) : null}
      <Ask
        danger
        open={leaving}
        title={t('mine.withdraw')}
        body={
          claims.length || hidden
            ? `${t('mine.withdraw.ask')} ${count('mine.withdraw.claims', claims.length || hidden)}`
            : t('mine.withdraw.ask')
        }
        yes={t('mine.withdraw')}
        busy={withdraw.isPending}
        onYes={() => withdraw.mutate()}
        onClose={() => setLeaving(false)}
      >
        <ErrorNote error={withdraw.error} />
      </Ask>
    </Screen>
  );
}

const styles = StyleSheet.create({
  photo: { height: 150 },
  body: { padding: space.gutter, gap: space.md },
  stock: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  pair: { flexDirection: 'row', gap: space.sm },
  half: { flex: 1, minWidth: 0 },
});
