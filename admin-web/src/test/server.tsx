import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { vi } from 'vitest';
import { keepTokens } from '../api/client';
import type { Tokens } from '../api/types';
import { App } from '../App';
import { LanguageProvider, type Language } from '../i18n';

export interface Asked {
  method: string;
  path: string;
  query: Record<string, string>;
  body: unknown;
  token: string | null;
}
type Answer = { status?: number; body?: unknown };
type Route = Answer | ((asked: Asked) => Answer);

export const apiError = (status: number, code: string, details = {}): Answer => ({
  status,
  body: { error: { code, message: code, details } },
});

/** Stands where the network is: routes by "METHOD /path", and a list of everything that was asked. */
export function serve(routes: Record<string, Route>) {
  const asked: Asked[] = [];
  const answer = (input: RequestInfo | URL, init: RequestInit = {}): Promise<Response> => {
    const url = new URL(String(input));
    const headers = new Headers(init.headers);
    const request: Asked = {
      method: init.method ?? 'GET',
      path: url.pathname.replace('/api/v1', ''),
      query: Object.fromEntries(url.searchParams),
      body: typeof init.body === 'string' ? (JSON.parse(init.body) as unknown) : undefined,
      token: headers.get('Authorization')?.replace('Bearer ', '') ?? null,
    };
    asked.push(request);
    const route = routes[`${request.method} ${request.path}`];
    if (!route) return Promise.reject(new Error(`No route for ${request.method} ${request.path}`));
    const { status = 200, body } = typeof route === 'function' ? route(request) : route;
    return Promise.resolve(new Response(status === 204 ? null : JSON.stringify(body), { status }));
  };
  vi.stubGlobal('fetch', vi.fn(answer));
  return {
    asked,
    to: (method: string, path: string) => asked.filter((r) => r.method === method && r.path === path),
  };
}

export const tokens = (over: Partial<Tokens['user']> = {}, n = 1): Tokens => ({
  access_token: `access-${n}`,
  refresh_token: `refresh-${n}`,
  expires_in: 900,
  user: { id: 'u-admin', first_name: 'مدير', last_name: 'النظام', role: 'admin', ...over },
});

export const CONFIG: Answer = { body: { app: { name_ar: 'السوق', name_en: 'Market' } } };

/** The whole admin site, opened at `path`. */
export function open(path: string, { signedIn = true, language = 'en' as Language } = {}) {
  localStorage.setItem('admin.language', language);
  if (signedIn) keepTokens(tokens());
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <LanguageProvider>
        <MemoryRouter initialEntries={[path]}>
          <App />
        </MemoryRouter>
      </LanguageProvider>
    </QueryClientProvider>,
  );
}
