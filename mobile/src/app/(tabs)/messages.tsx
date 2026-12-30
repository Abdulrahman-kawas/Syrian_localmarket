import { router } from 'expo-router';
import { StyleSheet, View } from 'react-native';
import { useConversations } from '@/api/queries';
import type { Conversation } from '@/api/types';
import { Button } from '@/components/Button';
import { Empty } from '@/components/Empty';
import { Loading } from '@/components/Loading';
import { Screen } from '@/components/Screen';
import { SignInFirst } from '@/components/SignInFirst';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { useNow } from '@/lib/useNow';
import { useUser } from '@/state/session';
import { parts } from '@/looks/parts';
import { useTheme } from '@/theme/ThemeProvider';
import { radius, space } from '@/theme/tokens';

export default function MessagesScreen() {
  const { t } = useI18n();
  const user = useUser();
  const now = useNow();
  const list = useConversations();
  if (!user) {
    return (
      <Screen root flush title={t('chat.title')}>
        <SignInFirst title="chat.empty.title" body="chat.empty.body" next="/messages" />
      </Screen>
    );
  }
  return (
    <Screen
      root
      flush
      title={t('chat.title')}
      onRefresh={() => void list.refetch()}
      refreshing={list.isRefetching && !list.isFetchedAfterMount}
    >
      {list.items.map((item, index) => (
        <Thread key={item.id} item={item} index={index} now={now} />
      ))}
      {list.hasNextPage ? (
        <Button
          kind="quiet"
          label={t('control.more')}
          busy={list.isFetchingNextPage}
          onPress={() => void list.fetchNextPage()}
        />
      ) : null}
      {list.items.length > 0 ? null : list.isSuccess ? (
        <Empty title={t('chat.empty.title')} body={t('chat.empty.body')} />
      ) : (
        <Loading error={list.error} onRetry={() => void list.refetch()} />
      )}
    </Screen>
  );
}

function Thread({ item, index, now }: { item: Conversation; index: number; now: Date }) {
  const { number, moment } = useI18n();
  const { colors, accent, soft, onSoft } = useTheme();
  const unread = item.unread_count > 0;
  return (
    <parts.Row
      index={index}
      minHeight={88}
      onPress={() => router.push({ pathname: '/chat/[id]', params: { id: item.id } })}
    >
      <View style={styles.line}>
        <Txt variant="heading" numberOfLines={1} style={styles.grow}>
          {item.with.name}
        </Txt>
        <Txt variant="meta" color={colors.inkSoft}>
          {moment(new Date(item.last_message_at), now)}
        </Txt>
      </View>
      <Txt variant="metaBold" color={accent} numberOfLines={1}>
        {item.listing_title}
      </Txt>
      <View style={styles.line}>
        <Txt
          variant={unread ? 'bodyBold' : 'body'}
          color={unread ? colors.ink : colors.inkSoft}
          numberOfLines={1}
          style={styles.grow}
        >
          {item.last_message ?? ''}
        </Txt>
        {unread ? (
          <View style={[styles.badge, { backgroundColor: soft }]}>
            <Txt variant="metaBold" color={onSoft} align="center">
              {number(item.unread_count)}
            </Txt>
          </View>
        ) : null}
      </View>
    </parts.Row>
  );
}

const styles = StyleSheet.create({
  line: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  grow: { flex: 1 },
  badge: { minWidth: 24, paddingHorizontal: 5, borderRadius: radius.tag },
});
