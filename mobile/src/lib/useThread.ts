import { useInfiniteQuery, useQuery, type InfiniteData } from '@tanstack/react-query';
import { useIsFocused } from 'expo-router';
import { useEffect, useState } from 'react';
import { queryClient } from '@/api/cache';
import { api } from '@/api/endpoints';
import { flat, POLL } from '@/api/queries';
import type { Message, Page, Thread, Uuid } from '@/api/types';
import { newId } from './ids';

type Pages = InfiniteData<Page<Message> | Thread, string | undefined>;

/** Puts messages in front of the newest page, each once: my own arrives both as an answer and in the next poll. */
export function withNewer(old: Pages | undefined, fresh: readonly Message[]): Pages | undefined {
  if (!old || fresh.length === 0) return old;
  const known = new Set(old.pages.flatMap((page) => page.items.map((message) => message.id)));
  const added = fresh.filter((message) => !known.has(message.id));
  if (added.length === 0) return old;
  const [first, ...rest] = old.pages;
  return { ...old, pages: [{ ...first, items: [...added, ...first.items] }, ...rest] };
}

export interface Outgoing {
  client_id: Uuid;
  content: string;
  failed: unknown;
}

/** One conversation, newest first: older pages on demand, new messages every five seconds while it is open. */
export function useThread(id: Uuid) {
  const focused = useIsFocused();
  const key = ['messages', id];
  const history = useInfiniteQuery({
    queryKey: key,
    queryFn: ({ pageParam }) => api.messages(id, { cursor: pageParam }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
    meta: { keep: true },
  });
  const messages = flat(history.data);
  const newest = messages[0]?.id;
  const put = (fresh: readonly Message[]) =>
    queryClient.setQueryData<Pages>(key, (old) => withNewer(old, fresh));

  const poll = useQuery({
    queryKey: ['messages.new', id],
    queryFn: async () => {
      const page = await api.messages(id, { after: newest });
      put(page.items);
      return { can_send: page.can_send, closed_by: page.closed_by };
    },
    enabled: history.isSuccess,
    subscribed: focused,
    refetchInterval: POLL.thread,
    gcTime: 0,
  });

  // Whatever is on the screen has been read.
  useEffect(() => {
    if (!focused || !newest) return;
    api.readConversation(id).then(
      () => {
        void queryClient.invalidateQueries({ queryKey: ['me'] });
        void queryClient.invalidateQueries({ queryKey: ['conversations'] });
      },
      () => {},
    );
  }, [id, focused, newest]);

  const [outgoing, setOutgoing] = useState<Outgoing[]>([]);
  const deliver = async (item: Outgoing) => {
    const mark = (failed: unknown) =>
      setOutgoing((all) => all.map((one) => (one.client_id === item.client_id ? { ...one, failed } : one)));
    mark(null);
    try {
      put([await api.sendMessage(id, item.client_id, item.content)]);
      setOutgoing((all) => all.filter((one) => one.client_id !== item.client_id));
    } catch (error) {
      mark(error);
    }
  };
  const send = (content: string) => {
    const item: Outgoing = { client_id: newId(), content, failed: null };
    setOutgoing((all) => [item, ...all]);
    void deliver(item);
  };
  // A message whose answer was lost comes back with the next poll: it is not waiting any more.
  const arrived = new Set(messages.map((message) => message.client_id));
  return {
    history,
    messages,
    /** Whether I may write, as the last answer said. */
    state: poll.data ?? null,
    outgoing: outgoing.filter((item) => !arrived.has(item.client_id)),
    send,
    retry: (item: Outgoing) => void deliver(item),
  };
}
