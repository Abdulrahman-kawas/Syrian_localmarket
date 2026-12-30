import { QueryClientProvider } from '@tanstack/react-query';
import { act, renderHook, waitFor } from '@testing-library/react-native';
import { router } from 'expo-router';
import { queryClient } from '@/api/cache';
import { ApiError } from '@/api/client';
import { api } from '@/api/endpoints';
import type { Tokens } from '@/api/types';
import { loadPendingCode, savePendingCode } from '@/state/pendingCode';
import { useSession } from '@/state/session';
import { useSignIn } from './useSignIn';

jest.mock('expo-router', () => ({ router: { dismissTo: jest.fn(), push: jest.fn() } }));

const tokens = { access_token: 'a', refresh_token: 'r', user: { first_name: 'هدى' } } as Tokens;
const nameNeeded = (first_name: string | null = null, last_name: string | null = null) =>
  new ApiError(409, 'NAME_NEEDED', '', { first_name, last_name });
const start = jest.spyOn(api, 'emailStart');
const verify = jest.spyOn(api, 'emailVerify');
const google = jest.spyOn(api, 'google');
const wrapper = ({ children }: { children: React.ReactNode }) => (
  <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
);
const open = async (next?: string) => (await renderHook(() => useSignIn(next), { wrapper })).result;
type Hook = Awaited<ReturnType<typeof open>>;
const sendTo = async (hook: Hook, address: string) => {
  await act(() => hook.current.setEmail(address));
  await act(() => hook.current.sendCode());
  await waitFor(() => expect(hook.current.step).toBe('code'));
};

beforeEach(() => {
  jest.clearAllMocks();
  savePendingCode(null);
  useSession.setState({ stored: null });
  start.mockResolvedValue({ expires_in: 600, resend_after: 60, dev_code: '123456' });
});
afterAll(() => queryClient.clear());

describe('the way in', () => {
  it('goes from an address to its code and back to the offer', async () => {
    verify.mockResolvedValue(tokens);
    const hook = await open('/listing/7');
    await sendTo(hook, ' huda@example.com ');
    expect(start).toHaveBeenCalledWith('huda@example.com', 'ar');
    expect(hook.current.sent?.devCode).toBe('123456');
    await act(() => hook.current.enterCode('123456'));
    await waitFor(() => expect(router.dismissTo).toHaveBeenCalledWith('/listing/7'));
    expect(useSession.getState().stored?.access).toBe('a');
    expect(loadPendingCode()).toBeNull();
  });

  it('asks for the names once and sends the same code again with them', async () => {
    verify.mockRejectedValueOnce(nameNeeded()).mockResolvedValueOnce(tokens);
    const hook = await open();
    await sendTo(hook, 'new@example.com');
    await act(() => hook.current.enterCode('111111'));
    await waitFor(() => expect(hook.current.step).toBe('names'));
    expect(hook.current.error).toBeNull();
    await act(() => hook.current.setNames({ first_name: ' هدى ', last_name: 'قباني' }));
    await act(() => hook.current.enterNames());
    await waitFor(() => expect(useSession.getState().stored).not.toBeNull());
    expect(verify).toHaveBeenLastCalledWith(
      { email: 'new@example.com', code: '111111', locale: 'ar', credential: undefined },
      { first_name: 'هدى', last_name: 'قباني' },
    );
  });

  it('keeps typed names when the code dies meanwhile', async () => {
    verify
      .mockRejectedValueOnce(nameNeeded())
      .mockRejectedValueOnce(new ApiError(410, 'CODE_EXPIRED', ''))
      .mockResolvedValueOnce(tokens);
    const hook = await open();
    await sendTo(hook, 'slow@example.com');
    await act(() => hook.current.enterCode('111111'));
    await waitFor(() => expect(hook.current.step).toBe('names'));
    await act(() => hook.current.setNames({ first_name: 'هدى', last_name: 'قباني' }));
    await act(() => hook.current.enterNames());
    await waitFor(() => expect(hook.current.step).toBe('code'));
    expect(hook.current.code).toBe('');
    await act(() => hook.current.enterCode('222222'));
    await waitFor(() => expect(useSession.getState().stored).not.toBeNull());
    expect(verify).toHaveBeenLastCalledWith(expect.objectContaining({ code: '222222' }), {
      first_name: 'هدى',
      last_name: 'قباني',
    });
  });

  it('starts the names with what Google knows', async () => {
    google.mockRejectedValueOnce(nameNeeded('رنا', null)).mockResolvedValueOnce(tokens);
    const hook = await open();
    await act(() => hook.current.enterGoogle('signed'));
    await waitFor(() => expect(hook.current.step).toBe('names'));
    expect(hook.current.names).toEqual({ first_name: 'رنا', last_name: '' });
    await act(() => hook.current.setNames({ first_name: 'رنا', last_name: 'الأحمد' }));
    await act(() => hook.current.enterNames());
    await waitFor(() => expect(google).toHaveBeenCalledTimes(2));
    expect(google).toHaveBeenLastCalledWith('signed', 'ar', { first_name: 'رنا', last_name: 'الأحمد' });
  });

  it('takes an address that Google does not vouch for to the code, and the credential with it', async () => {
    google.mockRejectedValue(
      new ApiError(401, 'GOOGLE_REFUSED', '', { reason: 'use_email', email: 'rana@company.example' }),
    );
    verify.mockResolvedValue(tokens);
    const hook = await open();
    await act(() => hook.current.enterGoogle('signed'));
    await waitFor(() => expect(hook.current.email).toBe('rana@company.example'));
    expect(hook.current.step).toBe('address');
    await act(() => hook.current.sendCode());
    await waitFor(() => expect(hook.current.step).toBe('code'));
    await act(() => hook.current.enterCode('123456'));
    await waitFor(() => expect(verify).toHaveBeenCalled());
    expect(verify.mock.calls[0][0]).toEqual({
      email: 'rana@company.example',
      code: '123456',
      locale: 'ar',
      credential: 'signed',
    });
  });

  it('clears a wrong code and stays', async () => {
    verify.mockRejectedValue(new ApiError(422, 'WRONG_CODE', ''));
    const hook = await open();
    await sendTo(hook, 'a@example.com');
    await act(() => hook.current.enterCode('000000'));
    await waitFor(() => expect(hook.current.error).toMatchObject({ code: 'WRONG_CODE' }));
    expect(hook.current).toMatchObject({ step: 'code', code: '' });
  });

  it('finds the code step again after the phone closed the app, but not after ten minutes', async () => {
    const hook = await open();
    await sendTo(hook, 'a@example.com');
    expect((await open()).current).toMatchObject({ step: 'code', email: 'a@example.com' });
    expect(loadPendingCode(Date.now() + 601_000)).toBeNull();
  });

  it('goes back step by step and forgets the first address', async () => {
    const hook = await open();
    await sendTo(hook, 'a@example.com');
    let more = false;
    await act(() => void (more = hook.current.back()));
    expect(more).toBe(true);
    expect(hook.current.step).toBe('address');
    expect(loadPendingCode()).toBeNull();
    await act(() => void (more = hook.current.back()));
    expect(more).toBe(false);
  });

  it('asks for no second code when the same address comes back within the minute', async () => {
    const hook = await open();
    await sendTo(hook, 'a@example.com');
    await act(() => void hook.current.back());
    await sendTo(hook, 'a@example.com');
    expect(start).toHaveBeenCalledTimes(1);
    await act(() => void hook.current.back());
    await sendTo(hook, 'b@example.com');
    expect(start).toHaveBeenLastCalledWith('b@example.com', 'ar');
  });
});
