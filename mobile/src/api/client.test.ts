import { ApiError, request, setCredentials } from './client';

const answer = (status: number, body: unknown) =>
  ({ ok: status < 400, status, json: async () => body }) as Response;
const mockHttp = jest.fn();
jest.mock('expo/fetch', () => ({ fetch: (...values: unknown[]) => mockHttp(...values) }));
const refused = answer(401, { error: { code: 'UNAUTHORIZED', message: '', details: {} } });
const tokenOf = (call: number) => mockHttp.mock.calls[call][1].headers.Authorization;

const session = (fresh: string | null) => {
  const refresh = jest.fn(async () => fresh);
  setCredentials({ access: () => 'old', refresh, language: () => 'en' });
  return refresh;
};
beforeEach(() => mockHttp.mockReset());

describe('a session that ran out', () => {
  it('is renewed once, and the call goes out again', async () => {
    session('new');
    mockHttp.mockResolvedValueOnce(refused).mockResolvedValueOnce(answer(200, { ok: true }));
    await expect(request('GET', '/listings')).resolves.toEqual({ ok: true });
    expect([tokenOf(0), tokenOf(1)]).toEqual(['Bearer old', 'Bearer new']);
  });
  it('that cannot be renewed ends in the refusal, without asking again as a stranger', async () => {
    session(null);
    mockHttp.mockResolvedValueOnce(refused);
    await expect(request('GET', '/listings')).rejects.toMatchObject({ code: 'UNAUTHORIZED', status: 401 });
    expect(mockHttp).toHaveBeenCalledTimes(1);
  });
  it('is no matter for what everybody may read', async () => {
    const refresh = session('new');
    mockHttp.mockResolvedValueOnce(refused);
    await expect(request('GET', '/public/offers', { anonymous: true })).rejects.toBeInstanceOf(ApiError);
    expect(tokenOf(0)).toBeUndefined();
    expect(refresh).not.toHaveBeenCalled();
  });
});
