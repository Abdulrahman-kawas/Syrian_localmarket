import * as Brightness from 'expo-brightness';
import { activateKeepAwakeAsync, deactivateKeepAwake } from 'expo-keep-awake';
import { useEffect } from 'react';
import { Platform } from 'react-native';

const TAG = 'show-code';

/** Full brightness and no sleep while a code is being shown; the user's own setting comes back afterwards. */
export function useBrightScreen(): void {
  useEffect(() => {
    const awake = activateKeepAwakeAsync(TAG).catch(() => {});
    return () => void awake.then(() => deactivateKeepAwake(TAG)).catch(() => {});
  }, []);
  useEffect(() => {
    if (Platform.OS === 'web') return;
    let before: number | null = null;
    let left = false;
    void (async () => {
      try {
        before = await Brightness.getBrightnessAsync();
        if (!left) await Brightness.setBrightnessAsync(1);
      } catch {
        // Some phones refuse. The number is still readable.
      }
    })();
    return () => {
      left = true;
      if (Platform.OS === 'android') void Brightness.restoreSystemBrightnessAsync().catch(() => {});
      else if (before !== null) void Brightness.setBrightnessAsync(before).catch(() => {});
    };
  }, []);
}
