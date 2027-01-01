import { fetch as expoFetch } from 'expo/fetch';
import { Platform } from 'react-native';
import { learnServerTime } from '@/lib/clock';
import { deviceId } from '@/lib/ids';
import { API_URL } from './config';

/** `OFFLINE`: no answer at all. Every other code comes from the API's error body. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = 'ApiError';
  }
}
export const isOffline = (error: unknown): boolean => error instanceof ApiError && error.code === 'OFFLINE';

type Query = Record<string, string | number | boolean | null | undefined>;
export interface RequestOptions {
  query?: Query;
  body?: unknown;
  idempotencyKey?: string;
  signal?: AbortSignal;
  /** Public and sign-in calls: never send or refresh a token. */
  anonymous?: boolean;
}

/** Set by the session, so that this file knows nothing about storage or screens. */
export interface Credentials {
  access: () => string | null;
  /** Resolves to a new access token, or null when the session is over. */
  refresh: () => Promise<string | null>;
  language: () => string;
}
let credentials: Credentials = {
  access: () => null,
  refresh: () => Promise.resolve(null),
  language: () => 'ar',
};
export const setCredentials = (next: Credentials) => {
  credentials = next;
};

const TIMEOUT_MS = 20_000;

export function buildQuery(query: Query = {}): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== '') params.set(key, String(value));
  }
  const text = params.toString();
  return text && `?${text}`;
}

async function send(
  method: string,
  path: string,
  options: RequestOptions,
  token: string | null,
): Promise<Response> {
  const isForm = options.body instanceof FormData;
  const headers: Record<string, string> = {
    Accept: 'application/json',
    'Accept-Language': credentials.language(),
    'X-Device-Id': deviceId(),
  };
  if (token) headers.Authorization = `Bearer ${token}`;
  if (options.idempotencyKey) headers['Idempotency-Key'] = options.idempotencyKey;
  if (options.body !== undefined && !isForm) headers['Content-Type'] = 'application/json';

  const controller = new AbortController();
  const abort = () => controller.abort();
  const timer = setTimeout(abort, isForm ? TIMEOUT_MS * 3 : TIMEOUT_MS);
  options.signal?.addEventListener('abort', abort);
  // React Native's own fetch cannot stream files on every platform; Expo's can, and the browser's is fine.
  const http = (Platform.OS === 'web' ? globalThis.fetch : expoFetch) as typeof fetch;
  try {
    return await http(`${API_URL}${path}${buildQuery(options.query)}`, {
      method,
      headers,
      body: isForm ? (options.body as FormData) : options.body && JSON.stringify(options.body),
      signal: controller.signal,
    } as RequestInit);
  } catch (error) {
    if (options.signal?.aborted) throw error;
    throw new ApiError(0, 'OFFLINE', 'No answer from the server');
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener('abort', abort);
  }
}

async function readError(response: Response): Promise<ApiError> {
  let body: { error?: { code?: string; message?: string; details?: Record<string, unknown> } } = {};
  try {
    body = (await response.json()) as typeof body;
  } catch {
    // A proxy's HTML page, for example.
  }
  // A gateway that cannot reach the API is the same to the user as no network.
  const fallback =
    response.status >= 502 && response.status <= 504 ? 'SERVICE_UNAVAILABLE' : 'INTERNAL_ERROR';
  return new ApiError(
    response.status,
    body.error?.code ?? fallback,
    body.error?.message ?? `HTTP ${response.status}`,
    body.error?.details ?? {},
  );
}

export async function request<T>(method: string, path: string, options: RequestOptions = {}): Promise<T> {
  const token = options.anonymous ? null : credentials.access();
  let sentAt = Date.now();
  let response = await send(method, path, options, token);
  if (response.status === 401 && token) {
    const fresh = await credentials.refresh();
    // No session any more: the 401 stands, and the screens go over to what a visitor sees.
    if (!fresh) throw await readError(response);
    sentAt = Date.now();
    response = await send(method, path, options, fresh);
  }
  if (!response.ok) throw await readError(response);
  if (response.status === 204) return undefined as T;
  let data: T;
  try {
    data = (await response.json()) as T;
  } catch {
    throw new ApiError(0, 'OFFLINE', 'The answer was cut off');
  }
  const serverTime = (data as { server_time?: unknown } | null)?.server_time;
  if (typeof serverTime === 'string') learnServerTime(serverTime, sentAt, Date.now());
  return data;
}
