import { download, request, type Query } from './client';
import type {
  AdminProvider,
  AdminReport,
  AdminUser,
  AdminUserDetail,
  AuditRow,
  Check,
  CustodyEvent,
  ExportGroup,
  Insights,
  Invoice,
  Job,
  Overview,
  OwnerCard,
  Page,
  Carrier,
  CarrierInput,
  Product,
  ProductInput,
  ProductName,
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
  checks: (query: Query) => get<Page<Check>>('/admin/verifications', query),
  decide: (id: Uuid, approve: boolean, reason?: string) =>
    post<Check>(`/admin/verifications/${id}/decide`, { approve, reason }),
  unverify: (type: 'users' | 'providers', id: Uuid, reason: string) =>
    post<unknown>(`/admin/${type}/${id}/unverify`, { reason }),
  products: (query: Query) => get<Product[]>('/products', query),
  allProducts: (query: Query) => get<Page<Product>>('/admin/products', query),
  addProduct: (product: ProductInput, from_name_id?: Uuid) =>
    post<Product>('/admin/products', { ...product, from_name_id }),
  changeProduct: (id: Uuid, body: Partial<ProductInput> & { active?: boolean }) =>
    request<Product>('PATCH', `/admin/products/${id}`, { body }),
  carriers: () => get<{ open: boolean; items: Carrier[] }>('/admin/carriers'),
  addCarrier: (body: CarrierInput) => post<Carrier>('/admin/carriers', body),
  changeCarrier: (id: Uuid, body: CarrierInput) =>
    request<Carrier>('PATCH', `/admin/carriers/${id}`, { body }),
  names: (query: Query) => get<Page<ProductName>>('/admin/product-names', query),
  linkName: (id: Uuid, product_id: Uuid) =>
    post<ProductName>(`/admin/product-names/${id}/link`, { product_id }),
  ignoreName: (id: Uuid) => post<ProductName>(`/admin/product-names/${id}/ignore`),
  insights: (query: Query) => get<Insights>('/admin/insights', query),
  exportMarket: (query: { from: string; to: string; group: ExportGroup }) =>
    download('/admin/insights/export', query),
  jobs: (state: 'dead' | 'due') => get<Job[]>('/admin/jobs', { state }),
  retryJob: (id: number) => post<undefined>(`/admin/jobs/${id}/retry`),
  invoices: (query: Query) => get<Page<Invoice>>('/admin/invoices', query),
  audit: (query: Query) => get<Page<AuditRow>>('/admin/audit', query),
};
