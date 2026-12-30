import { QueryClientProvider } from '@tanstack/react-query';
import { act, renderHook, waitFor } from '@testing-library/react-native';
import * as Notifications from 'expo-notifications';
import { router } from 'expo-router';
import { queryClient } from '@/api/cache';
import { api } from '@/api/endpoints';
import type { Config } from '@/api/types';
import { usePush, usePushQuestion } from './push';

jest.mock('expo-constants', () => ({
  __esModule: true,
  default: { expoConfig: { extra: { eas: { projectId: 'project-1' } } } },
}));
jest.mock('expo-router', () => ({ router: { push: jest.fn() } }));
jest.mock('@/state/session', () => ({ useUser: () => ({ id: 'me' }), onSignOut: () => {} }));
jest.mock('expo-notifications', () => ({
  AndroidImportance: { HIGH: 6 },
  setNotificationHandler: jest.fn(),
  setNotificationChannelAsync: jest.fn(async () => null),
  getPermissionsAsync: jest.fn(),
  requestPermissionsAsync: jest.fn(),
  getExpoPushTokenAsync: jest.fn(async () => ({ data: 'ExponentPushToken[x]' })),
  addNotificationReceivedListener: jest.fn(() => ({ remove: () => {} })),
  useLastNotificationResponse: jest.fn(() => null),
  clearLastNotificationResponse: jest.fn(),
}));

const phone = jest.mocked(Notifications);
const register = jest.spyOn(api, 'registerDevice').mockResolvedValue(undefined);
const answer = (granted: boolean, canAskAgain = true) =>
  ({ granted, canAskAgain }) as Notifications.NotificationPermissionsStatus;
const wrapper = ({ children }: { children: React.ReactNode }) => (
  <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
);
/** The background hook and the question, as on the screen with my appointments. */
const start = async (push: boolean) => {
  jest.spyOn(api, 'config').mockResolvedValue({ features: { push } } as Config);
  const view = await renderHook(
    () => {
      usePush();
      return usePushQuestion();
    },
    { wrapper },
  );
  // The configuration arrives first, then what the phone says about permission.
  await act(() => new Promise<void>((done) => setTimeout(done, 20)));
  return view;
};

beforeEach(() => {
  jest.clearAllMocks();
  queryClient.clear();
});
// Its timers for old data would keep the test run open.
afterAll(() => queryClient.clear());

describe('push', () => {
  it('leaves people alone while the server cannot send any', async () => {
    const { result } = await start(false);
    await waitFor(() => expect(api.config).toHaveBeenCalled());
    expect(result.current).toBeNull();
    expect(phone.getPermissionsAsync).not.toHaveBeenCalled();
  });

  it('registers the phone after the person said yes, not before', async () => {
    phone.getPermissionsAsync.mockResolvedValue(answer(false));
    phone.requestPermissionsAsync.mockResolvedValue(answer(true));
    const { result } = await start(true);
    await waitFor(() => expect(result.current).not.toBeNull());
    expect(register).not.toHaveBeenCalled();
    phone.getPermissionsAsync.mockResolvedValue(answer(true));
    await act(async () => result.current?.());
    await waitFor(() => expect(register).toHaveBeenCalledWith('ios', 'ExponentPushToken[x]'));
    expect(result.current).toBeNull();
  });

  it('does not ask again after a final no', async () => {
    phone.getPermissionsAsync.mockResolvedValue(answer(false, false));
    const { result } = await start(true);
    await waitFor(() => expect(phone.getPermissionsAsync).toHaveBeenCalled());
    expect(result.current).toBeNull();
    expect(register).not.toHaveBeenCalled();
  });

  it('opens what a tapped notice is about, once', async () => {
    phone.getPermissionsAsync.mockResolvedValue(answer(true));
    const data = { type: 'claim_accepted', notice_id: 'n-1', claim_id: 'c-1' };
    phone.useLastNotificationResponse.mockReturnValue({
      notification: { request: { content: { data } } },
    } as unknown as Notifications.NotificationResponse);
    const view = await start(true);
    await view.rerender({});
    expect(router.push).toHaveBeenCalledTimes(1);
    expect(router.push).toHaveBeenCalledWith({ pathname: '/claim/[id]', params: { id: 'c-1' } });
    expect(phone.clearLastNotificationResponse).toHaveBeenCalled();
  });
});
