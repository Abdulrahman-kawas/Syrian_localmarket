import type { Tokens } from './types';

const API_URL = (import.meta.env.VITE_API_URL ?? 'http://localhost:8000/api/v1').replace(/\/$/, '');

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

export type Query = Record<string, string | number | boolean | null | undefined>;

/**
 * The access token lives in memory only. The refresh token stays for this browser tab, so a reload does not
 * sign the admin out and closing the tab does.
 */
const REFRESH = 'admin.refresh';
let access: string | null = null;
let ended: () => void = () => {};
export const onSessionEnd = (listener: () => void) => {
  ended = listener;
};
export const hasSession = () => sessionStorage.getItem(REFRESH) !== null;
export function keepTokens(tokens: Tokens): void {
  access = tokens.access_token;
  sessionStorage.setItem(REFRESH, tokens.refresh_token);
}
export function dropTokens(): string | null {
  const refresh = sessionStorage.getItem(REFRESH);
  access = null;
  sessionStorage.removeItem(REFRESH);
  return refresh;
}

function toQuery(query: Query = {}): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== '') params.set(key, String(value));
  }
  const text = params.toString();
  return text && `?${text}`;
}

async function send(method: string, path: string, body?: unknown): Promise<Response> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (access) headers.Authorization = `Bearer ${access}`;
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  try {
    return await fetch(API_URL + path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      // A product added a minute ago has to be found, and nothing about people stays on this computer.
      cache: 'no-store',
      signal: AbortSignal.timeout(20_000),
    });
  } catch {
    throw new ApiError(0, 'OFFLINE', 'No answer from the server');
  }
}

async function read<T>(response: Response): Promise<T> {
  if (response.status === 204) return undefined as T;
  const body = (await response.json().catch(() => null)) as
    (T & { error?: { code?: string; message?: string; details?: Record<string, unknown> } }) | null;
  if (response.ok && body !== null) return body;
  throw new ApiError(
    response.status,
    body?.error?.code ?? 'INTERNAL_ERROR',
    body?.error?.message ?? `HTTP ${response.status}`,
    body?.error?.details ?? {},
  );
}

let refreshing: Promise<boolean> | null = null;
/** Many requests may find the token expired at once; they all wait for one refresh. */
function refresh(): Promise<boolean> {
  refreshing ??= (async () => {
    const token = sessionStorage.getItem(REFRESH);
    if (!token) return false;
    try {
      keepTokens(await read<Tokens>(await send('POST', '/auth/refresh', { refresh_token: token })));
      return true;
    } catch (error) {
      // No network is not the end of a session; a refused token is.
      if (error instanceof ApiError && error.status !== 401 && error.status !== 403) throw error;
      dropTokens();
      ended();
      return false;
    }
  })().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

type Options = { query?: Query; body?: unknown };
async function answer(method: string, path: string, options: Options): Promise<Response> {
  const url = path + toQuery(options.query);
  if (!access && hasSession()) await refresh();
  let response = await send(method, url, options.body);
  if (response.status === 401 && hasSession() && (await refresh())) {
    response = await send(method, url, options.body);
  }
  return response;
}

export const request = async <T>(method: string, path: string, options: Options = {}): Promise<T> =>
  read<T>(await answer(method, path, options));

/** A file from the API, as text. */
export async function download(path: string, query: Query): Promise<string> {
  const response = await answer('GET', path, { query });
  return response.ok ? response.text() : read<never>(response);
}

/** Signing in is the only call that never carries a token. */
export async function signIn(identifier: string, password: string): Promise<Tokens> {
  dropTokens();
  const tokens = await read<Tokens>(await send('POST', '/auth/login', { identifier, password }));
  if (tokens.user.role !== 'admin') {
    void send('POST', '/auth/logout', { refresh_token: tokens.refresh_token }).catch(() => {});
    throw new ApiError(403, 'NOT_ADMIN', 'This account is not an admin');
  }
  keepTokens(tokens);
  return tokens;
}
export async function signOut(): Promise<void> {
  const token = dropTokens();
  if (token) await send('POST', '/auth/logout', { refresh_token: token }).catch(() => {});
}
