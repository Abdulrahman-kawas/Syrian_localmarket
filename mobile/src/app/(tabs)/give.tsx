import { router } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { useMyListings } from '@/api/queries';
import type { OwnerCard } from '@/api/types';
import { Button } from '@/components/Button';
import { Segmented } from '@/components/Choice';
import { Empty } from '@/components/Empty';
import { Loading } from '@/components/Loading';
import { FoodPhoto } from '@/components/FoodPhoto';
import { Screen } from '@/components/Screen';
import { SignInFirst } from '@/components/SignInFirst';
import { courseState } from '@/components/timeCourse';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { useNow } from '@/lib/useNow';
import { useUser } from '@/state/session';
import { parts } from '@/looks/parts';
import { useTheme } from '@/theme/ThemeProvider';
import { space } from '@/theme/tokens';

export default function GiveScreen() {
  const { t } = useI18n();
  const user = useUser();
  const now = useNow();
  const [when, setWhen] = useState<'live' | 'past'>('live');
  const mine = useMyListings(when);

  if (!user) {
    return (
      <Screen root flush title={t('tab.give')}>
        <SignInFirst title="mine.empty.title" body="auth.needed" next="/give" />
      </Screen>
    );
  }
  return (
    <Screen
      root
      flush
      title={t('tab.give')}
      onRefresh={() => void mine.refetch()}
      refreshing={mine.isRefetching && !mine.isFetchedAfterMount}
      dock={<Button icon="plus" label={t('post.submit')} onPress={() => router.push('/post')} />}
    >
      <View style={styles.choice}>
        <Segmented
          label={t('mine.title')}
          value={when}
          onChange={setWhen}
          options={[
            { value: 'live', label: t('mine.live') },
            { value: 'past', label: t('mine.past') },
          ]}
        />
      </View>
      {mine.items.map((card, index) => (
        <MineRow key={card.id} card={card} index={index} now={now} />
      ))}
      {mine.hasNextPage ? (
        <Button
          kind="quiet"
          label={t('control.more')}
          busy={mine.isFetchingNextPage}
          onPress={() => void mine.fetchNextPage()}
        />
      ) : null}
      {mine.items.length > 0 ? null : mine.isSuccess ? (
        <Empty title={t('mine.empty.title')} body={t('mine.empty.body')} />
      ) : (
        <Loading error={mine.error} onRetry={() => void mine.refetch()} />
      )}
    </Screen>
  );
}

function MineRow({ card, index, now }: { card: OwnerCard; index: number; now: Date }) {
  const { t, until, price, number } = useI18n();
  const { colors } = useTheme();
  const end = new Date(card.pickup_end);
  const course = courseState(new Date(card.pickup_start), end, now);
  return (
    <parts.Row
      index={index}
      minHeight={112}
      onPress={() => router.push({ pathname: '/offer/[id]', params: { id: card.id } })}
      photo={<FoodPhoto image={card.image} category={card.category} style={styles.photo} />}
    >
      <Txt variant="heading" numberOfLines={1}>
        {card.title}
      </Txt>
      <Txt variant="metaBold" color={colors.inkSoft} numberOfLines={1}>
        {[
          card.price === null ? t('offers.sakbeh') : price(Number(card.price)),
          card.provider.name,
          t('offers.left', { n: card.quantity_available }),
        ]
          .filter(Boolean)
          .join('، ')}
      </Txt>
      <Txt variant="meta" color={colors.inkSoft} numberOfLines={1}>
        {t('mine.counts', { reserved: number(card.quantity_reserved), handed: number(card.quantity_handed) })}
      </Txt>
      {card.status === 'active' || card.status === 'reserved' ? (
        <parts.TimeLeft {...course} text={until(end, now)} />
      ) : (
        <Txt variant="metaBold" color={colors.urgent}>
          {t(`status.${card.status}`)}
        </Txt>
      )}
    </parts.Row>
  );
}

const styles = StyleSheet.create({
  choice: { paddingHorizontal: space.gutter, paddingVertical: space.md },
  photo: { width: 96 },
});
