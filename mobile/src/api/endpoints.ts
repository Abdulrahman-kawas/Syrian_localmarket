import { request, type RequestOptions } from './client';
import type {
  Block,
  CategoryInfo,
  Channel,
  Claim,
  ClaimReportKind,
  CodeSent,
  Config,
  Conversation,
  Coverage,
  FeedFilters,
  FeedPage,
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
  Place,
  Point,
  Presence,
  Provider,
  ProviderInput,
  Role,
  SyncAnswer,
  Tiles,
  Tokens,
  Uuid,
} from './types';

const get = <T>(path: string, query?: RequestOptions['query'], signal?: AbortSignal) =>
  request<T>('GET', path, { query, signal });
const post = <T>(path: string, body: unknown = {}, extra: RequestOptions = {}) =>
  request<T>('POST', path, { body, ...extra });
const open = { anonymous: true };

export interface SignupInput {
  first_name: string;
  last_name: string;
  phone: string;
  email?: string;
  password: string;
  locale: 'ar' | 'en';
  channel: Channel;
}

/** One function per endpoint of the contract. */
export const api = {
  config: () => get<Config>('/config'),
  governorates: () => get<GovernorateInfo[]>('/governorates'),
  categories: () => get<CategoryInfo[]>('/categories'),
  coverage: (at: Point) => get<Coverage>('/geo/coverage', { ...at }),
  places: (q: string, governorate?: string, signal?: AbortSignal) =>
    get<Place[]>('/geo/places', { q, governorate, limit: 8 }, signal),

  signup: (input: SignupInput) => post<CodeSent>('/auth/signup', input, open),
  resend: (user_id: Uuid) => post<CodeSent>('/auth/resend', { user_id }, open),
  verify: (user_id: Uuid, code: string) => post<Tokens>('/auth/verify', { user_id, code }, open),
  login: (identifier: string, password: string) =>
    post<Tokens>('/auth/login', { identifier, password }, open),
  refresh: (refresh_token: string) => post<Tokens>('/auth/refresh', { refresh_token }, open),
  logout: (refresh_token: string) => post<void>('/auth/logout', { refresh_token }, open),
  forgot: (identifier: string) =>
    post<{ expires_in: number; dev_code: string | null }>('/auth/password/forgot', { identifier }, open),
  reset: (identifier: string, code: string, new_password: string) =>
    post<void>('/auth/password/reset', { identifier, code, new_password }, open),

  me: () => get<Me>('/users/me'),
  updateMe: (patch: Partial<Pick<Me, 'first_name' | 'last_name' | 'locale' | 'governorate'>>) =>
    request<Me>('PATCH', '/users/me', { body: patch }),
  deleteMe: (password: string) => request<void>('DELETE', '/users/me', { body: { password } }),
  registerDevice: (platform: 'android' | 'ios', token: string) =>
    request<void>('PUT', '/users/me/device', { body: { platform, token } }),
  notices: (cursor?: string) => get<Page<Notice>>('/users/me/notices', { cursor }),
  readNotices: (up_to_id: Uuid) => post<void>('/users/me/notices/read', { up_to_id }),
  blocks: () => get<Block[]>('/blocks'),
  block: (who: { claim_id: Uuid } | { conversation_id: Uuid }) => post<{ id: Uuid }>('/blocks', who),
  unblock: (id: Uuid) => request<void>('DELETE', `/blocks/${id}`),

  createProvider: (input: ProviderInput) => post<Provider>('/providers', input),
  provider: (id: Uuid) => get<Provider>(`/providers/${id}`),
  updateProvider: (id: Uuid, patch: Partial<ProviderInput>) =>
    request<Provider>('PATCH', `/providers/${id}`, { body: patch }),
  members: (id: Uuid) => get<Member[]>(`/providers/${id}/members`),
  addMember: (id: Uuid, phone: string) => post<Member>(`/providers/${id}/members`, { phone }),
  removeMember: (id: Uuid, user: Uuid) => request<void>('DELETE', `/providers/${id}/members/${user}`),

  upload: (file: FormData) => request<Image>('POST', '/media', { body: file }),
  createListing: (input: ListingInput, idempotencyKey: Uuid) =>
    post<Listing>('/listings', input, { idempotencyKey }),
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
    get<Page<Message>>(`/conversations/${id}/messages`, where),
  sendMessage: (id: Uuid, client_id: Uuid, content: string) =>
    post<Message>(`/conversations/${id}/messages`, { client_id, content }),
  readConversation: (id: Uuid) => post<void>(`/conversations/${id}/read`),
};
