import Constants from 'expo-constants';
import * as Notifications from 'expo-notifications';
import { AndroidImportance } from 'expo-notifications';
import { useQuery } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useEffect } from 'react';
import { Platform } from 'react-native';
import { queryClient } from '@/api/cache';
import { api } from '@/api/endpoints';
import { useConfig } from '@/api/queries';
import type { Notice } from '@/api/types';
import { useI18n } from '@/i18n';
import { useUser } from '@/state/session';
import { noticeTarget } from './noticeTarget';

const CHANNEL = 'default';
const PERMISSION = ['pushPermission'];
/** Given by `eas init`. Without it there is no address to send to, and the app stays as it is. */
const projectId = (Constants.expoConfig?.extra?.eas as { projectId?: string } | undefined)?.projectId;

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowBanner: true,
    shouldShowList: true,
    shouldPlaySound: false,
    shouldSetBadge: false,
  }),
});

async function register(): Promise<void> {
  if (!projectId || (Platform.OS !== 'android' && Platform.OS !== 'ios')) return;
  const { data } = await Notifications.getExpoPushTokenAsync({ projectId });
  await api.registerDevice(Platform.OS, data);
}

/** Whether push can work here at all, and what the person said about it. Asked again when the app comes back. */
function usePermission() {
  const wanted = (useConfig()?.features.push ?? false) && projectId !== undefined;
  const { data } = useQuery({
    queryKey: PERMISSION,
    queryFn: () => Notifications.getPermissionsAsync(),
    enabled: wanted,
    staleTime: 0,
  });
  return wanted ? data : undefined;
}

/** News reaches a closed app, and a tap on it opens what it is about. */
export function usePush(): void {
  const { t } = useI18n();
  const me = useUser()?.id;
  const permission = usePermission();
  const possible = permission !== undefined;
  const allowed = permission?.granted ?? false;
  const channel = t('me.notices');

  useEffect(() => {
    if (!me || !allowed) return;
    // Next start tries again; until then the list in the app has everything.
    register().catch(() => {});
  }, [me, allowed]);

  // Android asks for permission only when there is a channel already.
  useEffect(() => {
    if (Platform.OS !== 'android' || !possible) return;
    void Notifications.setNotificationChannelAsync(CHANNEL, {
      name: channel,
      importance: AndroidImportance.HIGH,
    }).catch(() => {});
  }, [possible, channel]);

  // Something changed on the other side: what is on screen is out of date.
  useEffect(() => {
    const arrival = Notifications.addNotificationReceivedListener(
      () => void queryClient.invalidateQueries({ type: 'active' }),
    );
    return () => arrival.remove();
  }, []);

  const tapped = Notifications.useLastNotificationResponse()?.notification.request.content.data;
  useEffect(() => {
    if (!tapped || !me) return;
    const { type, ...data } = tapped as { type?: Notice['type'] } & Notice['data'];
    Notifications.clearLastNotificationResponse();
    if (type) router.push(noticeTarget({ type, data }));
  }, [tapped, me]);
}

/** Asks for permission, or null when there is nothing to ask. */
export function usePushQuestion(): (() => Promise<void>) | null {
  const permission = usePermission();
  if (!permission || permission.granted || !permission.canAskAgain) return null;
  return async () => {
    queryClient.setQueryData(PERMISSION, await Notifications.requestPermissionsAsync());
  };
}
