import {
  keepPreviousData,
  useInfiniteQuery,
  useMutation,
  useQuery,
  type InfiniteData,
  type UseMutationOptions,
} from '@tanstack/react-query';
import { useIsFocused } from 'expo-router';
import { useSession, useUser } from '@/state/session';
import { isAgreed } from '@/lib/describe';
import { rememberKit } from '@/state/kits';
import { queryClient } from './cache';
import { api } from './endpoints';
import type { Box } from '@/map/geo';
import type {
  Claim,
  Conversation,
  FeedFilters,
  FeedPage,
  Listing,
  MapFilters,
  Me,
  Page,
  Point,
  Role,
  ShopPin,
  TeaserFilters,
  TeaserPage,
  Uuid,
} from './types';

/** Times from the contract, section 10. Nothing polls while its screen is covered or the app is away. */
const POLL = { awaiting: 5_000, giver: 10_000, other: 15_000, me: 60_000, thread: 5_000 } as const;

const flat = <T>(data: InfiniteData<Page<T>> | undefined): T[] =>
  data?.pages.flatMap((page) => page.items) ?? [];

export const useConfigQuery = () =>
  useQuery({ queryKey: ['config'], queryFn: api.config, staleTime: 5 * 60_000, meta: { keep: true } });
export const useConfig = () => useConfigQuery().data;
export const useCategories = () =>
  useQuery({ queryKey: ['categories'], queryFn: api.categories, staleTime: Infinity, meta: { keep: true } })
    .data;
export const useGovernorates = () =>
  useQuery({ queryKey: ['governorates'], queryFn: api.governorates, meta: { keep: true } }).data;

/** My own details changed: the kept session and every screen that shows them learn it together. */
export function putMe(me: Me): void {
  useSession.getState().setMe(me);
  queryClient.setQueryData(['me'], me);
}

export function useMe() {
  const signedIn = useSession((s) => s.stored !== null);
  const focused = useIsFocused();
  return useQuery({
    queryKey: ['me'],
    queryFn: async () => {
      const me = await api.me();
      useSession.getState().setMe(me);
      return me;
    },
    enabled: signedIn && focused,
    refetchInterval: POLL.me,
  });
}

/**
 * The newest feed this phone still has. A start without a network does not know where it is, so it asks for the
 * governorate while what it saved was "near me": any saved offers are better than an empty screen.
 */
function lastFeed(filters: FeedFilters): { data: InfiniteData<FeedPage>; at: number } | null {
  const saved = queryClient
    .getQueryCache()
    .findAll({ queryKey: ['feed'], predicate: (query) => query.meta?.keep === true })
    .filter(
      ({ queryKey, state }) =>
        state.data !== undefined && (queryKey[1] as FeedFilters).offer_type === filters.offer_type,
    )
    .sort((a, b) => b.state.dataUpdatedAt - a.state.dataUpdatedAt)[0];
  return saved ? { data: saved.state.data as InfiniteData<FeedPage>, at: saved.state.dataUpdatedAt } : null;
}

export function useFeed(filters: FeedFilters) {
  const query = useInfiniteQuery({
    queryKey: ['feed', filters],
    queryFn: ({ pageParam, signal }) => api.feed(filters, pageParam, signal),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
    placeholderData: keepPreviousData,
    meta: { keep: !filters.q && !filters.provider_id },
  });
  const saved = query.data || filters.q || filters.provider_id ? null : lastFeed(filters);
  const data = query.data ?? saved?.data;
  return {
    ...query,
    cards: flat(data),
    summary: data?.pages[0]?.summary ?? null,
    updatedAt: saved?.at ?? query.dataUpdatedAt,
  };
}

/** For visitors: what is on offer in one governorate, without prices or givers. */
export const useTeasers = (filters: TeaserFilters) =>
  useQuery({
    queryKey: ['teasers', filters],
    queryFn: ({ signal }) => api.teasers(filters, signal),
    placeholderData: keepPreviousData,
    meta: { keep: true },
  });
export const useTeaser = (id: Uuid) =>
  useQuery({
    queryKey: ['teaser', id],
    queryFn: () => api.teaser(id),
    enabled: Boolean(id),
    // Pressed in a list: what stood there is known already.
    initialData: () =>
      queryClient
        .getQueriesData<TeaserPage>({ queryKey: ['teasers'] })
        .flatMap(([, page]) => page?.items ?? [])
        .find((teaser) => teaser.id === id),
    initialDataUpdatedAt: 0,
  });
export const usePublicMap = () =>
  useQuery({ queryKey: ['publicMap'], queryFn: api.publicMap, staleTime: 60_000, meta: { keep: true } });

/** Offers of one pin, soonest to close first. */
export const useOffersOf = (ids: readonly Uuid[]) =>
  useQuery({
    queryKey: ['offers', ids],
    queryFn: ({ signal }) => api.feed({ ids: ids.join(',') }, undefined, signal),
    enabled: ids.length > 0,
  });

/** What the map shows for one view.  */
export function useMapView(box: Box | null, zoom: number, filters: MapFilters) {
  return useQuery({
    queryKey: ['map', box, Math.floor(zoom), filters],
    queryFn: ({ signal }) => api.map(box ?? [], Math.floor(zoom), filters, signal),
    enabled: box !== null,
    placeholderData: keepPreviousData,
    gcTime: 5 * 60_000,
  });
}

const NO_SHOPS: ShopPin[] = [];
/** Every shop of the view, also those without an offer today. */
export function useShops(box: Box | null) {
  const query = useQuery({
    queryKey: ['shops', box],
    queryFn: ({ signal }) => api.shops(box as Box, signal),
    enabled: box !== null,
    placeholderData: keepPreviousData,
    // The server allows sixty such requests a minute, and shops do not move.
    staleTime: 60_000,
    gcTime: 5 * 60_000,
    retry: false,
  });
  return box ? (query.data?.items ?? NO_SHOPS) : NO_SHOPS;
}
export const useStreetShops = (street: string, at: Point) =>
  useQuery({
    queryKey: ['shops', 'street', street, at],
    queryFn: ({ signal }) => api.shopsOnStreet(street, at, signal),
    staleTime: 60_000,
    gcTime: 5 * 60_000,
  });

export const useListing = (id: Uuid, near?: Point) =>
  useQuery({
    queryKey: ['listing', id],
    queryFn: () => api.listing(id, near),
    enabled: Boolean(id),
    meta: { keep: true },
  });

export function useMyListings(state: 'live' | 'past') {
  const signedIn = useUser() !== null;
  const query = useInfiniteQuery({
    queryKey: ['mine', state],
    queryFn: ({ pageParam }) => api.myListings(state, pageParam),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
    enabled: signedIn,
    meta: { keep: true },
  });
  return { ...query, items: flat(query.data) };
}

export function useClaims(role: Role, state: 'open' | 'closed') {
  const signedIn = useUser() !== null;
  const focused = useIsFocused();
  const query = useInfiniteQuery({
    queryKey: ['claims', role, state],
    queryFn: async ({ pageParam }) => {
      const page = await api.claims(role, state, pageParam);
      page.items.forEach(rememberKit);
      return page;
    },
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
    enabled: signedIn,
    staleTime: 0,
    subscribed: focused,
    refetchInterval: state === 'open' ? (role === 'giver' ? POLL.giver : POLL.other) : false,
    meta: { keep: true },
  });
  return { ...query, items: flat(query.data) };
}

const pollFor = (claim: Claim | undefined) => {
  if (!claim) return false;
  if (claim.state === 'awaiting_giver') return POLL.awaiting;
  // Declared by one side: the other side's answer is still to come.
  if (claim.state === 'completed' && !isAgreed(claim.handover) && !claim.handover?.disputed_at)
    return POLL.other;
  if (claim.state !== 'reserved') return false;
  return claim.role === 'giver' ? POLL.giver : POLL.other;
};

export function useClaim(id: Uuid) {
  const focused = useIsFocused();
  return useQuery({
    queryKey: ['claim', id],
    queryFn: async () => {
      const claim = await api.getClaim(id);
      rememberKit(claim);
      return claim;
    },
    enabled: Boolean(id),
    subscribed: focused,
    refetchInterval: (query) => pollFor(query.state.data),
    // Opened from a list, or without a network: start from what the lists already know.
    initialData: () => claimFromLists(id),
    initialDataUpdatedAt: 0,
    meta: { keep: true },
  });
}

function claimFromLists(id: Uuid): Claim | undefined {
  const lists = queryClient.getQueriesData<InfiniteData<Page<Claim>>>({ queryKey: ['claims'] });
  for (const [, data] of lists) {
    const found = flat(data).find((claim) => claim.id === id);
    if (found) return found;
  }
  return undefined;
}

/** Every answer that carries a claim goes through here, so all screens agree at once. */
export function putClaim(claim: Claim): void {
  rememberKit(claim);
  queryClient.setQueryData(['claim', claim.id], claim);
  for (const key of ['claims', 'me', 'mine', 'feed']) void queryClient.invalidateQueries({ queryKey: [key] });
  void queryClient.invalidateQueries({ queryKey: ['listing', claim.listing.id] });
}
export function putListing(listing: Listing): void {
  queryClient.setQueryData(['listing', listing.id], listing);
  for (const key of ['mine', 'feed']) void queryClient.invalidateQueries({ queryKey: [key] });
}

/** A mutation whose answer is the claim's new state. */
export const useClaimAction = <V = void>(
  mutationFn: (value: V) => Promise<Claim>,
  options: Omit<UseMutationOptions<Claim, Error, V>, 'mutationFn'> = {},
) =>
  useMutation({
    ...options,
    mutationFn,
    onSuccess: (claim, value, result, context) => {
      putClaim(claim);
      return options.onSuccess?.(claim, value, result, context);
    },
    onError: (error, value, result, context) => {
      // Somebody else moved first: show what is true now.
      void queryClient.invalidateQueries({ queryKey: ['claim'] });
      return options.onError?.(error, value, result, context);
    },
  });

export function useConversations() {
  const signedIn = useUser() !== null;
  const focused = useIsFocused();
  const query = useInfiniteQuery({
    queryKey: ['conversations'],
    queryFn: ({ pageParam }) => api.conversations(pageParam),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
    enabled: signedIn,
    subscribed: focused,
    refetchInterval: POLL.other,
    meta: { keep: true },
  });
  return { ...query, items: flat(query.data) };
}

/** A conversation's title and state come from the list; one just opened is known from the answer that opened it. */
export function useConversation(id: Uuid): Conversation | null {
  const { items } = useConversations();
  const opened = useQuery<Conversation>({
    queryKey: ['conversation', id],
    queryFn: () => Promise.reject(new Error('known from elsewhere')),
    enabled: false,
  }).data;
  return items.find((item) => item.id === id) ?? opened ?? null;
}
export function openedConversation(conversation: Conversation): void {
  queryClient.setQueryData(['conversation', conversation.id], conversation);
  void queryClient.invalidateQueries({ queryKey: ['conversations'] });
}

export function useNotices() {
  const signedIn = useUser() !== null;
  const query = useInfiniteQuery({
    queryKey: ['notices'],
    queryFn: ({ pageParam }) => api.notices(pageParam),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
    enabled: signedIn,
    staleTime: 0,
    meta: { keep: true },
  });
  return { ...query, items: flat(query.data) };
}

export const useProvider = (id: Uuid) =>
  useQuery({ queryKey: ['provider', id], queryFn: () => api.provider(id), enabled: Boolean(id) });

/** My requests to be checked, newest first. */
export function useVerifications() {
  const signedIn = useUser() !== null;
  return useQuery({
    queryKey: ['verifications'],
    queryFn: api.verifications,
    enabled: signedIn,
    staleTime: 0,
  });
}

export { flat, POLL };
