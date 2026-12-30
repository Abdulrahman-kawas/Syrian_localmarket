import { router } from 'expo-router';
import { useEffect } from 'react';
import { StyleSheet, View } from 'react-native';
import { queryClient } from '@/api/cache';
import { api } from '@/api/endpoints';
import { useNotices } from '@/api/queries';
import { Button } from '@/components/Button';
import { Empty } from '@/components/Empty';
import { Loading } from '@/components/Loading';
import { Screen } from '@/components/Screen';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { noticeTarget, oncePerChat } from '@/lib/noticeTarget';
import { useNow } from '@/lib/useNow';
import { parts } from '@/looks/parts';
import { useTheme } from '@/theme/ThemeProvider';
import { radius, space } from '@/theme/tokens';

export default function NoticesScreen() {
  const { t, moment } = useI18n();
  const { colors, soft } = useTheme();
  const now = useNow();
  const list = useNotices();
  const newest = list.items[0];
  const unread = newest !== undefined && !newest.read;
  const newestId = newest?.id;

  // Opening the list is reading it. The marks stay until the next visit.
  useEffect(() => {
    if (!unread || !newestId) return;
    api.readNotices(newestId).then(
      () => void queryClient.invalidateQueries({ queryKey: ['me'] }),
      () => {},
    );
  }, [unread, newestId]);

  return (
    <Screen
      flush
      title={t('me.notices')}
      onRefresh={() => void list.refetch()}
      refreshing={list.isRefetching && !list.isFetchingNextPage}
    >
      {oncePerChat(list.items).map((notice, index) => (
        <parts.Row
          key={notice.id}
          index={index}
          minHeight={72}
          onPress={() => router.push(noticeTarget(notice))}
        >
          <View style={styles.line}>
            {notice.read ? null : <View style={[styles.mark, { backgroundColor: soft }]} />}
            <Txt variant={notice.read ? 'body' : 'bodyBold'} style={styles.text}>
              {t(`notice.${notice.type}`, {
                title: notice.data.title ?? '',
                name: notice.data.name ?? '',
              })}
            </Txt>
          </View>
          <Txt variant="meta" color={colors.inkSoft}>
            {moment(new Date(notice.created_at), now)}
          </Txt>
        </parts.Row>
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
        <Empty title={t('notice.empty.title')} body={t('notice.empty.body')} />
      ) : (
        <Loading error={list.error} onRetry={() => void list.refetch()} />
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  line: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  mark: { width: 12, height: 12, borderRadius: radius.tag },
  text: { flex: 1 },
});
