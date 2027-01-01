import { useMutation } from '@tanstack/react-query';
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { ActivityIndicator, FlatList, StyleSheet, View } from 'react-native';
import { queryClient } from '@/api/cache';
import { isOffline } from '@/api/client';
import { api } from '@/api/endpoints';
import { useConversation } from '@/api/queries';
import type { Conversation, Message } from '@/api/types';
import { ErrorNote } from '@/components/ErrorNote';
import { Field } from '@/components/Field';
import { Icon } from '@/components/Icon';
import { Loading } from '@/components/Loading';
import { Press } from '@/components/Press';
import { goBack, Screen } from '@/components/Screen';
import { Ask } from '@/components/Sheet';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { errorText } from '@/i18n/errors';
import { useNow } from '@/lib/useNow';
import { useThread, type Outgoing } from '@/lib/useThread';
import { useTheme } from '@/theme/ThemeProvider';
import { border, radius, size, space } from '@/theme/tokens';

type Line = { kind: 'sent'; message: Message } | { kind: 'going'; item: Outgoing };

export default function ChatScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useI18n();
  const { colors, accent } = useTheme();
  const about = useConversation(id);
  const { history, messages, state, outgoing, send, retry } = useThread(id);
  const standing = state ?? about;
  const [typed, setTyped] = useState('');
  const [blocking, setBlocking] = useState(false);
  const lines: Line[] = [
    ...outgoing.map((item) => ({ kind: 'going' as const, item })),
    ...messages.map((message) => ({ kind: 'sent' as const, message })),
  ];
  const block = useMutation({
    mutationFn: () => api.block({ conversation_id: id }),
    onSuccess: () => {
      for (const key of ['conversations', 'blocks', 'feed']) {
        void queryClient.invalidateQueries({ queryKey: [key] });
      }
      setBlocking(false);
      goBack();
    },
  });
  const submit = () => {
    const text = typed.trim();
    if (!text) return;
    send(text);
    setTyped('');
  };

  return (
    <Screen
      flush
      scroll={false}
      title={about?.with.name ?? t('chat.title')}
      action={
        about && (about.with.kind === null || about.with.kind === 'individual') ? (
          <Press
            onPress={() => setBlocking(true)}
            style={styles.block}
            pressedStyle={{ backgroundColor: colors.pressed }}
          >
            <Txt variant="bodyBold" color={colors.danger}>
              {t('chat.block')}
            </Txt>
          </Press>
        ) : undefined
      }
      dock={
        standing?.can_send === false ? (
          <Txt align="center">
            {t(standing.closed_by ? `chat.closed.${standing.closed_by}` : 'chat.closed')}
          </Txt>
        ) : (
          <View style={styles.write}>
            <View style={styles.field}>
              <Field
                hideLabel
                label={t('chat.write')}
                placeholder={t('chat.write')}
                value={typed}
                onChangeText={setTyped}
                maxLength={1000}
                submitBehavior="submit"
                returnKeyType="send"
                onSubmitEditing={submit}
              />
            </View>
            <Press
              aria-label={t('action.send')}
              disabled={!typed.trim()}
              onPress={submit}
              style={[styles.send, { backgroundColor: typed.trim() ? colors.strong : colors.band }]}
              pressedStyle={{ backgroundColor: colors.pressed }}
            >
              <Icon name="send" color={typed.trim() ? colors.onStrong : colors.inkSoft} />
            </Press>
          </View>
        )
      }
    >
      {about ? <Subject about={about} /> : null}
      {history.isSuccess || messages.length > 0 ? (
        <FlatList
          inverted
          data={lines}
          keyExtractor={(line) => (line.kind === 'sent' ? line.message.client_id : line.item.client_id)}
          renderItem={({ item }) => <Bubble line={item} onRetry={retry} />}
          contentContainerStyle={styles.list}
          keyboardDismissMode="on-drag"
          onEndReached={() => {
            if (history.hasNextPage && !history.isFetchingNextPage) void history.fetchNextPage();
          }}
          ListFooterComponent={history.isFetchingNextPage ? <ActivityIndicator color={accent} /> : undefined}
        />
      ) : (
        <Loading error={history.error} onRetry={() => void history.refetch()} />
      )}
      <Ask
        danger
        open={blocking}
        title={t('chat.block')}
        body={t('chat.block.ask', { name: about?.with.name ?? '' })}
        yes={t('chat.block')}
        busy={block.isPending}
        onYes={() => block.mutate()}
        onClose={() => setBlocking(false)}
      >
        <ErrorNote error={block.error} />
      </Ask>
    </Screen>
  );
}

/** What the conversation is about, one tap away. */
function Subject({ about }: { about: Conversation }) {
  const { colors, accent } = useTheme();
  const open = () =>
    about.claim_id
      ? router.push({ pathname: '/claim/[id]', params: { id: about.claim_id } })
      : router.push({ pathname: '/listing/[id]', params: { id: about.listing_id } });
  return (
    <Press
      onPress={open}
      style={[styles.subject, { backgroundColor: colors.band, borderColor: colors.line }]}
      pressedStyle={{ backgroundColor: colors.pressed }}
    >
      <Icon name={about.claim_id ? 'dates' : 'give'} size={20} color={accent} />
      <Txt variant="bodyBold" numberOfLines={1} style={styles.field}>
        {about.listing_title}
      </Txt>
      <Icon name="next" size={16} color={colors.inkSoft} />
    </Press>
  );
}

function Bubble({ line, onRetry }: { line: Line; onRetry: (item: Outgoing) => void }) {
  const i18n = useI18n();
  const { t, moment } = i18n;
  const { colors, soft, onSoft } = useTheme();
  const now = useNow();
  const mine = line.kind === 'going' || line.message.mine;
  const text = line.kind === 'sent' ? line.message.content : line.item.content;
  return (
    <View style={[styles.bubbleRow, mine ? styles.mine : styles.theirs]}>
      <View style={[styles.bubble, { backgroundColor: mine ? soft : colors.raised }]}>
        <Txt color={mine ? onSoft : colors.ink} selectable>
          {text}
        </Txt>
      </View>
      {line.kind === 'sent' ? (
        <Txt variant="meta" color={colors.inkSoft}>
          {moment(new Date(line.message.created_at), now)}
        </Txt>
      ) : line.item.failed ? (
        <Press onPress={() => onRetry(line.item)} style={styles.retry}>
          <Txt variant="metaBold" color={colors.danger}>
            {/* Without a network the reason is already in the first words. */}
            {[
              `${t('chat.failed')}.`,
              isOffline(line.item.failed) ? null : errorText(i18n, line.item.failed, now),
              t('action.retry'),
            ]
              .filter(Boolean)
              .join(' ')}
          </Txt>
        </Press>
      ) : (
        <Txt variant="meta" color={colors.inkSoft}>
          {t('chat.sending')}
        </Txt>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  block: { minHeight: size.touch, justifyContent: 'center', paddingHorizontal: space.sm },
  write: { flexDirection: 'row', gap: space.sm, alignItems: 'flex-end' },
  field: { flex: 1, minWidth: 0 },
  send: {
    width: size.touch + 2,
    height: size.touch + 2,
    borderRadius: radius.control,
    alignItems: 'center',
    justifyContent: 'center',
  },
  subject: {
    minHeight: size.touch,
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.sm,
    paddingHorizontal: space.gutter,
    borderBottomWidth: border.hairline,
  },
  list: { paddingHorizontal: space.gutter, paddingVertical: space.md, gap: space.md },
  bubbleRow: { maxWidth: '84%', gap: 2 },
  mine: { alignSelf: 'flex-start', alignItems: 'flex-start' },
  theirs: { alignSelf: 'flex-end', alignItems: 'flex-end' },
  bubble: { paddingHorizontal: space.md, paddingVertical: space.sm, borderRadius: radius.control },
  retry: { minHeight: size.touch, justifyContent: 'center' },
});
