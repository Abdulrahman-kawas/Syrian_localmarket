import { create } from 'zustand';
import { isOffline } from '@/api/client';
import { api } from '@/api/endpoints';
import type { HandoverEvent, SyncAnswer, Uuid } from '@/api/types';
import { kv } from './kv';
import { onSignOut } from './session';

export interface QueuedHandover extends HandoverEvent {
  claim_id: Uuid;
  /** The phone checked the QR's signature itself, so the stones may lock, with the "saved" sentence. */
  verified: boolean;
}

interface Outbox {
  queue: QueuedHandover[];
  /** Answers that need telling, by claim: anything other than plain success. */
  answers: Record<Uuid, SyncAnswer>;
  add: (event: QueuedHandover) => void;
  /** Sends everything in order. Safe to call at any time. */
  flush: () => Promise<SyncAnswer[]>;
  clear: () => void;
}

const KEY = 'outbox.v1';
const MAX = 50;

function load(): QueuedHandover[] {
  try {
    const parsed: unknown = JSON.parse(kv.get(KEY) ?? '[]');
    return Array.isArray(parsed) ? (parsed as QueuedHandover[]) : [];
  } catch {
    return [];
  }
}

export const useOutbox = create<Outbox>((set, get) => {
  const save = (queue: QueuedHandover[]) => {
    kv.set(KEY, JSON.stringify(queue));
    set({ queue });
  };
  let running: Promise<SyncAnswer[]> | null = null;

  const run = async (): Promise<SyncAnswer[]> => {
    const all: SyncAnswer[] = [];
    while (get().queue.length > 0) {
      const batch = get().queue.slice(0, MAX);
      let answers: SyncAnswer[];
      try {
        answers = await api.sync(batch.map(({ verified: _, ...event }) => event));
      } catch (error) {
        if (isOffline(error)) return all;
        throw error;
      }
      // Only answered events leave the phone; anything added meanwhile stays.
      const answered = new Set(answers.map((answer) => answer.client_event_id));
      if (answered.size === 0) return all;
      save(get().queue.filter((event) => !answered.has(event.client_event_id)));
      set({
        answers: { ...get().answers, ...Object.fromEntries(answers.map((a) => [a.claim_id, a])) },
      });
      all.push(...answers);
    }
    return all;
  };

  return {
    queue: load(),
    answers: {},
    add: (event) => save([...get().queue.filter((e) => e.claim_id !== event.claim_id), event]),
    flush: () => (running ??= run().finally(() => (running = null))),
    clear: () => {
      save([]);
      set({ answers: {} });
    },
  };
});

onSignOut(() => useOutbox.getState().clear());
