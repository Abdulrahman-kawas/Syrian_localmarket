import { createSyncStoragePersister } from '@tanstack/query-sync-storage-persister';
import { focusManager, onlineManager, QueryClient, type InfiniteData } from '@tanstack/react-query';
import type { PersistedClient, PersistQueryClientOptions } from '@tanstack/react-query-persist-client';
import * as Network from 'expo-network';
import { AppState, Platform } from 'react-native';
import { kv } from '@/state/kv';
import { forgetKits } from '@/state/kits';
import { onSignOut } from '@/state/session';
import { ApiError, isOffline } from './client';

const DAY = 24 * 60 * 60 * 1000;

declare module '@tanstack/react-query' {
  interface Register {
    /** `keep`: survives a restart, so the app opens with its last picture of the world. */
    queryMeta: { keep?: boolean };
  }
}

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // The client itself knows when there is no network, and old data stays on screen meanwhile.
      networkMode: 'always',
      staleTime: 30_000,
      gcTime: 7 * DAY,
      retry: (failures, error) =>
        failures < 2 &&
        (isOffline(error) || (error instanceof ApiError && error.status >= 500 && error.status !== 501)),
      retryDelay: (attempt) => 1000 * 2 ** attempt,
    },
    mutations: { networkMode: 'always', retry: false },
  },
});

// On phones React Query cannot see the app going to the background or the network coming back.
if (Platform.OS !== 'web') {
  AppState.addEventListener('change', (state) => focusManager.setFocused(state === 'active'));
  onlineManager.setEventListener((setOnline) => {
    const subscription = Network.addNetworkStateListener((state) => setOnline(state.isConnected !== false));
    return () => subscription.remove();
  });
}

const isPaged = (data: unknown): data is InfiniteData<unknown> =>
  typeof data === 'object' && data !== null && 'pages' in data && 'pageParams' in data;

/** Long lists keep their first page only, and handover secrets never reach this file. */
export function serializeCache(client: PersistedClient): string {
  const queries = client.clientState.queries.map((query) => {
    const { data } = query.state;
    if (!isPaged(data)) return query;
    const first = { pages: data.pages.slice(0, 1), pageParams: data.pageParams.slice(0, 1) };
    return { ...query, state: { ...query.state, data: first } };
  });
  return JSON.stringify(
    { ...client, clientState: { ...client.clientState, queries } },
    (key, value: unknown) => (key === 'proof_kit' ? null : value),
  );
}

const persister = createSyncStoragePersister({
  key: 'cache.v1',
  storage: { getItem: kv.get, setItem: kv.set, removeItem: (key) => kv.set(key, '') },
  serialize: serializeCache,
  throttleTime: 2000,
});

export const persistOptions: Omit<PersistQueryClientOptions, 'queryClient'> = {
  persister,
  maxAge: 7 * DAY,
  buster: '3',
  dehydrateOptions: {
    shouldDehydrateQuery: (query) => query.state.data !== undefined && query.meta?.keep === true,
    shouldDehydrateMutation: () => false,
  },
};

/** Queries that belong to nobody and may stay when an account leaves. */
const PUBLIC = new Set([
  'config',
  'categories',
  'governorates',
  'coverage',
  'products',
  'teasers',
  'teaser',
  'publicMap',
]);
onSignOut(() => {
  forgetKits();
  queryClient.removeQueries({ predicate: (query) => !PUBLIC.has(String(query.queryKey[0])) });
});
