import { router } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';
import { useClaims } from '@/api/queries';
import type { Claim } from '@/api/types';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { Segmented } from '@/components/Choice';
import { ClaimRow } from '@/components/ClaimRow';
import { Empty } from '@/components/Empty';
import { Loading } from '@/components/Loading';
import { Screen } from '@/components/Screen';
import { SectionTitle } from '@/components/SectionTitle';
import { SignInFirst } from '@/components/SignInFirst';
import { useI18n } from '@/i18n';
import { usePushQuestion } from '@/lib/push';
import { useNow } from '@/lib/useNow';
import { useOutbox } from '@/state/outbox';
import { useUser } from '@/state/session';
import { space } from '@/theme/tokens';

const open = (id: string) => router.push({ pathname: '/claim/[id]', params: { id } });

export default function DatesScreen() {
  const { t, count, moment } = useI18n();
  const user = useUser();
  const now = useNow();
  const [when, setWhen] = useState<'open' | 'closed'>('open');
  const giving = useClaims('giver', when);
  const taking = useClaims('receiver', when);
  const queue = useOutbox((s) => s.queue);
  const askForPush = usePushQuestion();
  const saved = new Set(queue.map((event) => event.claim_id));

  if (!user) {
    return (
      <Screen root flush title={t('tab.dates')}>
        <SignInFirst title="dates.empty.title" body="dates.signIn" next="/dates" />
      </Screen>
    );
  }
  const lists = [giving, taking];
  const refresh = () => lists.forEach((list) => void list.refetch());
  const loading = lists.some((list) => list.isPending);
  const failed = lists.find((list) => list.isError);
  const nothing = !loading && lists.every((list) => list.items.length === 0);
  const section = (title: string, list: typeof giving) =>
    list.items.length > 0 ? (
      <View>
        <SectionTitle text={title} />
        {list.items.map((claim: Claim, index) => (
          <ClaimRow
            key={claim.id}
            claim={claim}
            index={index}
            now={now}
            saved={saved.has(claim.id)}
            onPress={open}
          />
        ))}
        {list.hasNextPage ? (
          <Button
            kind="quiet"
            label={t('control.more')}
            busy={list.isFetchingNextPage}
            onPress={() => void list.fetchNextPage()}
          />
        ) : null}
      </View>
    ) : null;

  return (
    <Screen
      root
      flush
      title={t('tab.dates')}
      onRefresh={refresh}
      refreshing={lists.some((list) => list.isRefetching && !list.isFetchedAfterMount)}
    >
      <View style={{ paddingHorizontal: space.gutter, paddingTop: space.md }}>
        <Segmented
          label={t('tab.dates')}
          value={when}
          onChange={setWhen}
          options={[
            { value: 'open', label: t('dates.open') },
            { value: 'closed', label: t('dates.past') },
          ]}
        />
      </View>
      {queue.length > 0 ? (
        <Banner kind="urgent" icon="offline" text={count('dates.queued', queue.length)} />
      ) : failed && !nothing ? (
        <Banner
          kind="urgent"
          icon="offline"
          text={t('common.savedAt', { time: moment(new Date(failed.dataUpdatedAt), now) })}
        />
      ) : askForPush ? (
        <Banner text={t('push.ask')} action={{ label: t('push.yes'), onPress: () => void askForPush() }} />
      ) : null}
      {loading || (failed && nothing) ? <Loading error={failed?.error} onRetry={refresh} /> : null}
      {nothing && !failed ? (
        <Empty
          title={t('dates.empty.title')}
          body={t('dates.empty.body')}
          action={{ label: t('tab.near'), onPress: () => router.navigate('/') }}
        />
      ) : null}
      {section(t('dates.giving'), giving)}
      {section(t('dates.taking'), taking)}
    </Screen>
  );
}
