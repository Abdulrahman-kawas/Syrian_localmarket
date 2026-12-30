import { request, type Query } from './client';
import type {
  AdminProvider,
  AdminReport,
  AdminUser,
  AdminUserDetail,
  AuditRow,
  CustodyEvent,
  Job,
  Overview,
  OwnerCard,
  Page,
  ReportStatus,
  SearchHit,
  Trace,
  Uuid,
} from './types';

const get = <T>(path: string, query?: Query) => request<T>('GET', path, { query });
const post = <T>(path: string, body?: unknown) => request<T>('POST', path, { body });

export type ListingAction = 'freeze' | 'unfreeze' | 'hide' | 'unhide';
export type Notice = { kind: 'food_warning' | 'food_clear'; note_ar?: string; note_en?: string };

export const api = {
  config: () => get<{ app: { name_ar: string; name_en: string } }>('/config'),
  overview: () => get<Overview>('/admin/overview'),
  search: (q: string) => get<{ hits: SearchHit[] }>('/admin/search', { q }).then(({ hits }) => hits),
  traceClaim: (claim_id: Uuid) => get<Trace>('/admin/trace', { claim_id }),
  traceListing: (listing_id: Uuid) => get<Trace>('/admin/trace', { listing_id }),
  events: (query: Query) => get<Page<CustodyEvent>>('/admin/trace', query),
  reports: (query: Query) => get<Page<AdminReport>>('/admin/reports', query),
  updateReport: (id: Uuid, body: { status: ReportStatus; admin_note?: string }) =>
    request<AdminReport>('PATCH', `/admin/reports/${id}`, { body }),
  listings: (query: Query) => get<Page<OwnerCard>>('/admin/listings', query),
  actOnListing: (id: Uuid, action: ListingAction, reason: string) =>
    post<unknown>(`/admin/listings/${id}/${action}`, { reason }),
  notifyTakers: (id: Uuid, notice: Notice) =>
    post<{ notified: number }>(`/admin/listings/${id}/notify-takers`, notice),
  providers: (query: Query) => get<Page<AdminProvider>>('/admin/providers', query),
  provider: (id: Uuid) => get<AdminProvider>(`/admin/providers/${id}`),
  users: (query: Query) => get<Page<AdminUser>>('/admin/users', query),
  user: (id: Uuid) => get<AdminUserDetail>(`/admin/users/${id}`),
  suspend: (type: 'users' | 'providers', id: Uuid, on: boolean, reason: string) =>
    post<unknown>(`/admin/${type}/${id}/suspend`, { on, reason }),
  jobs: (state: 'dead' | 'due') => get<Job[]>('/admin/jobs', { state }),
  retryJob: (id: number) => post<undefined>(`/admin/jobs/${id}/retry`),
  audit: (query: Query) => get<Page<AuditRow>>('/admin/audit', query),
};
