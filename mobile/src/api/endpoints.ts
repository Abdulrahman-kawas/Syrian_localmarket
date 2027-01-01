import type { Box } from '@/map/geo';
import { request, type RequestOptions } from './client';
import { orElse, placeHits, withNote } from './older';
import type {
  Block,
  CategoryInfo,
  Claim,
  ClaimReportKind,
  CodeSent,
  Config,
  Conversation,
  Coverage,
  FeedFilters,
  FeedPage,
  GeoAddress,
  GeoHit,
  GovernorateInfo,
  HandoverEvent,
  Image,
  Listing,
  ListingInput,
  ListingPatch,
  ListingReportKind,
  MapFilters,
  MapResponse,
  Me,
  Member,
  Message,
  Notice,
  OwnerCard,
  Page,
  Point,
  Presence,
  Product,
  Provider,
  ProviderInput,
  PublicMap,
  Role,
  ShopPin,
  SyncAnswer,
  Teaser,
  TeaserFilters,
  TeaserPage,
  Thread,
  Tiles,
  Tokens,
  Uuid,
  Verification,
  VerificationInput,
} from './types';

const get = <T>(path: string, query?: RequestOptions['query'], signal?: AbortSignal) =>
  request<T>('GET', path, { query, signal });
const post = <T>(path: string, body: unknown = {}, extra: RequestOptions = {}) =>
  request<T>('POST', path, { body, ...extra });
const open = { anonymous: true };
/** The same for everybody, so no name goes along and caches on the way may answer. */
const read = <T>(path: string, query?: RequestOptions['query'], signal?: AbortSignal) =>
  request<T>('GET', path, { query, signal, ...open });

/** Sent the first time only, after the server asked for them. */
export interface Names {
  first_name: string;
  last_name: string;
}
export type AccountPatch = Partial<
  Pick<Me, 'first_name' | 'last_name' | 'alias' | 'locale' | 'governorate' | 'phone'>
>;

/** One function per endpoint of the contract. */
export const api = {
  config: () => read<Config>('/config'),
  governorates: () => read<GovernorateInfo[]>('/governorates'),
  categories: () => read<CategoryInfo[]>('/categories'),
  coverage: (at: Point) => get<Coverage>('/geo/coverage', { ...at }),
  geoAddress: ({ lat, lng }: Point, signal?: AbortSignal) =>
    read<GeoAddress>('/geo/address', { lat, lng }, signal),
  geoSearch: (q: string, at: Point, signal?: AbortSignal) =>
    read<GeoHit[]>('/geo/search', { q, lat: at.lat, lng: at.lng, limit: 6 }, signal).catch(
      orElse(async () => placeHits(await read('/geo/places', { q, limit: 6 }, signal))),
    ),
  shops: (box: Box, signal?: AbortSignal) =>
    get<{ items: ShopPin[]; capped: boolean }>('/shops', { bbox: box.join(',') }, signal).catch(
      orElse(() => ({ items: [], capped: false })),
    ),
  shopsOnStreet: (street: string, { lat, lng }: Point, signal?: AbortSignal) =>
    get<{ items: ShopPin[] }>('/shops/on-street', { street, lat, lng }, signal).catch(
      orElse(() => ({ items: [] })),
    ),

  teasers: (filters: TeaserFilters, signal?: AbortSignal) =>
    read<TeaserPage>('/public/offers', { ...filters, limit: 24 }, signal),
  teaser: (id: Uuid) => read<Teaser>(`/public/offers/${id}`),
  publicMap: () => read<PublicMap>('/public/map'),

  google: (credential: string, locale: string, names?: Names) =>
    post<Tokens>('/auth/google', { credential, locale, ...names }, open),
  emailStart: (email: string, locale: string) => post<CodeSent>('/auth/email/start', { email, locale }, open),
  /** `credential`: one that Google gave but that only a code could prove. The next time one press is enough. */
  emailVerify: (input: { email: string; code: string; locale: string; credential?: string }, names?: Names) =>
    post<Tokens>('/auth/email/verify', { ...input, ...names }, open),
  refresh: (refresh_token: string) => post<Tokens>('/auth/refresh', { refresh_token }, open),
  logout: (refresh_token: string) => post<void>('/auth/logout', { refresh_token }, open),

  me: () => get<Me>('/users/me'),
  updateMe: (patch: AccountPatch) => request<Me>('PATCH', '/users/me', { body: patch }),
  deleteMe: (proof: { code: string } | { password: string }) =>
    request<void>('DELETE', '/users/me', { body: proof }),
  registerDevice: (platform: 'android' | 'ios', token: string) =>
    request<void>('PUT', '/users/me/device', { body: { platform, token } }),
  notices: (cursor?: string) => get<Page<Notice>>('/users/me/notices', { cursor }),
  readNotices: (up_to_id: Uuid) => post<void>('/users/me/notices/read', { up_to_id }),
  blocks: () => get<Block[]>('/blocks'),
  block: (who: { claim_id: Uuid } | { conversation_id: Uuid }) => post<{ id: Uuid }>('/blocks', who),
  unblock: (id: Uuid) => request<void>('DELETE', `/blocks/${id}`),

  createProvider: (input: ProviderInput) => post<Provider>('/providers', withNote(input)),
  provider: (id: Uuid) => get<Provider>(`/providers/${id}`),
  updateProvider: (id: Uuid, patch: Partial<ProviderInput>) =>
    request<Provider>('PATCH', `/providers/${id}`, { body: withNote(patch) }),
  members: (id: Uuid) => get<Member[]>(`/providers/${id}/members`),
  addMember: (id: Uuid, who: { email: string } | { phone: string }) =>
    post<Member>(`/providers/${id}/members`, who),
  removeMember: (id: Uuid, user: Uuid) => request<void>('DELETE', `/providers/${id}/members/${user}`),

  verifications: () => get<Verification[]>('/verifications/mine'),
  askVerification: (input: VerificationInput) => post<Verification>('/verifications', input),

  products: (q?: string, limit = 12, signal?: AbortSignal) =>
    get<Product[]>('/products', { q, limit }, signal),
  upload: (file: FormData) => request<Image>('POST', '/media', { body: file }),
  createListing: (input: ListingInput, idempotencyKey: Uuid) =>
    post<Listing>('/listings', withNote(input), { idempotencyKey }),
  feed: (filters: FeedFilters, cursor?: string, signal?: AbortSignal) =>
    get<FeedPage>('/listings', { ...filters, cursor }, signal),
  myListings: (state: 'live' | 'past', cursor?: string) =>
    get<Page<OwnerCard>>('/listings/mine', { state, cursor }),
  listing: (id: Uuid, near?: Point) => get<Listing>(`/listings/${id}`, { ...near }),
  updateListing: (id: Uuid, patch: ListingPatch) =>
    request<Listing>('PATCH', `/listings/${id}`, { body: patch }),
  setStock: (id: Uuid, quantity_available: number) =>
    request<Listing>('PUT', `/listings/${id}/stock`, { body: { quantity_available } }),
  withdraw: (id: Uuid, cancel_claims: boolean) =>
    request<void>('DELETE', `/listings/${id}`, { query: { cancel_claims } }),
  reportListing: (id: Uuid, kind: ListingReportKind, note?: string) =>
    post<{ id: Uuid }>(`/listings/${id}/report`, { kind, note }),
  map: (bbox: readonly number[], zoom: number, filters: MapFilters, signal?: AbortSignal) =>
    get<MapResponse>('/map', { bbox: bbox.join(','), zoom, ...filters }, signal),

  claim: (listing_id: Uuid, quantity: number, idempotencyKey: Uuid) =>
    post<Claim>('/claims', { listing_id, quantity }, { idempotencyKey }),
  claims: (role: Role, state: 'open' | 'closed', cursor?: string) =>
    get<Page<Claim>>('/claims', { role, state, cursor }),
  getClaim: (id: Uuid) => get<Claim>(`/claims/${id}`),
  accept: (id: Uuid) => post<Claim>(`/claims/${id}/accept`),
  decline: (id: Uuid) => post<Claim>(`/claims/${id}/decline`),
  cancel: (id: Uuid, reason?: string) => post<Claim>(`/claims/${id}/cancel`, { reason }),
  sharePhone: (id: Uuid, on: boolean) => post<Claim>(`/claims/${id}/share-phone`, { on }),
  giverAbsent: (id: Uuid, device_location?: Point & { accuracy_m: number }) =>
    post<Claim>(`/claims/${id}/giver-absent`, { device_location }),
  presence: (id: Uuid, showing_step: number | null) =>
    post<Presence>(`/claims/${id}/presence`, { showing_step }),
  tiles: (id: Uuid) => post<Tiles>(`/claims/${id}/tiles`),
  handover: (id: Uuid, event: HandoverEvent) => post<Claim>(`/claims/${id}/handover`, event),
  sync: (events: (HandoverEvent & { claim_id: Uuid })[]) => post<SyncAnswer[]>('/handovers/sync', { events }),
  confirm: (id: Uuid, agree: boolean, note?: string) => post<Claim>(`/claims/${id}/confirm`, { agree, note }),
  reportClaim: (id: Uuid, kind: ClaimReportKind, note?: string, media_ids?: Uuid[]) =>
    post<{ id: Uuid }>(`/claims/${id}/report`, { kind, note, media_ids }),

  openConversation: (about: { claim_id: Uuid } | { listing_id: Uuid }) =>
    post<Conversation>('/conversations', about),
  conversations: (cursor?: string) => get<Page<Conversation>>('/conversations', { cursor }),
  messages: (id: Uuid, where: { cursor?: string; after?: Uuid }) =>
    get<Thread>(`/conversations/${id}/messages`, where),
  sendMessage: (id: Uuid, client_id: Uuid, content: string) =>
    post<Message>(`/conversations/${id}/messages`, { client_id, content }),
  readConversation: (id: Uuid) => post<void>(`/conversations/${id}/read`),
};
