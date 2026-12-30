import { describe, expect, it, vi } from 'vitest';
import { apiError, serve, tokens } from '../test/server';
import { hasSession, keepTokens, onSessionEnd, request, signIn } from './client';

describe('sign-in', () => {
  it('keeps the refresh token for this tab and sends the access token along', async () => {
    const server = serve({ 'POST /auth/login': { body: tokens() }, 'GET /admin/jobs': { body: [] } });
    await signIn('admin@example.com', 'secret-password');
    expect(server.asked[0]).toMatchObject({
      body: { identifier: 'admin@example.com', password: 'secret-password' },
      token: null,
    });
    await request('GET', '/admin/jobs');
    expect(server.asked[1].token).toBe('access-1');
    expect(sessionStorage.length).toBe(1);
    expect(JSON.stringify({ ...sessionStorage })).not.toContain('access-1');
  });

  it('refuses a person who is not an admin, and closes the session the API had opened', async () => {
    const server = serve({
      'POST /auth/login': { body: tokens({ role: 'user' }) },
      'POST /auth/logout': { status: 204 },
    });
    await expect(signIn('layla@example.com', 'secret-password')).rejects.toMatchObject({ code: 'NOT_ADMIN' });
    expect(hasSession()).toBe(false);
    expect(server.to('POST', '/auth/logout')[0].body).toEqual({ refresh_token: 'refresh-1' });
  });
});

describe('an expired access token', () => {
  const routes = (refreshed: () => ReturnType<typeof apiError>) => ({
    'POST /auth/refresh': refreshed,
    'GET /admin/overview': ({ token }: { token: string | null }) =>
      token === 'access-2' ? { body: { ok: true } } : apiError(401, 'UNAUTHORIZED'),
  });

  it('is renewed once for all requests that find it expired', async () => {
    const server = serve(routes(() => ({ body: tokens({}, 2) })));
    keepTokens(tokens());
    const answers = await Promise.all([1, 2, 3].map(() => request('GET', '/admin/overview')));
    expect(answers).toEqual([{ ok: true }, { ok: true }, { ok: true }]);
    expect(server.to('POST', '/auth/refresh')).toHaveLength(1);
  });

  it('ends the session when the API refuses to renew it', async () => {
    serve(routes(() => apiError(401, 'REFRESH_INVALID')));
    keepTokens(tokens());
    const ended = vi.fn();
    onSessionEnd(ended);
    await expect(request('GET', '/admin/overview')).rejects.toMatchObject({ status: 401 });
    expect(ended).toHaveBeenCalledOnce();
    expect(hasSession()).toBe(false);
  });

  it('keeps the session when the API is only down', async () => {
    serve(routes(() => apiError(503, 'INTERNAL_ERROR')));
    keepTokens(tokens());
    await expect(request('GET', '/admin/overview')).rejects.toMatchObject({ status: 503 });
    expect(hasSession()).toBe(true);
  });
});

describe('request', () => {
  it('leaves empty filters out of the address', async () => {
    const server = serve({ 'GET /admin/users': { body: { items: [] } } });
    await request('GET', '/admin/users', {
      query: { q: 'ليلى', cursor: undefined, governorate: '', limit: 0 },
    });
    expect(server.asked[0].query).toEqual({ q: 'ليلى', limit: '0' });
  });
  it('tells silence from an answer', async () => {
    vi.stubGlobal('fetch', () => Promise.reject(new TypeError('Failed to fetch')));
    await expect(request('GET', '/admin/users')).rejects.toMatchObject({ status: 0, code: 'OFFLINE' });
  });
  it('survives an error page that is not JSON', async () => {
    vi.stubGlobal('fetch', () => Promise.resolve(new Response('<html>Bad gateway</html>', { status: 502 })));
    await expect(request('GET', '/admin/users')).rejects.toMatchObject({
      status: 502,
      code: 'INTERNAL_ERROR',
    });
  });
});
