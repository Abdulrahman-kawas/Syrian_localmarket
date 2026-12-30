import { PersistQueryClientProvider } from '@tanstack/react-query-persist-client';
import { useFonts } from 'expo-font';
import { LocaleProvider, Stack } from 'expo-router';
import * as SplashScreen from 'expo-splash-screen';
import { useEffect } from 'react';
import { persistOptions, queryClient } from '@/api/cache';
import { DEV_TOOLS } from '@/api/config';
import { DirectionRoot } from '@/components/DirectionRoot';
import { useI18n } from '@/i18n';
import { usePush } from '@/lib/push';
import { useBackgroundWork } from '@/lib/useBackgroundWork';
import { tokens } from '@/looks';
import { ThemeProvider, useTheme } from '@/theme/ThemeProvider';

void SplashScreen.preventAutoHideAsync();

const SCREEN = { slide: null, fade: 'fade', none: 'none' } as const;

export const unstable_settings = { anchor: '(tabs)' };

export default function RootLayout() {
  const [loaded, failed] = useFonts(tokens.fonts);
  // A font that fails to load must not keep anyone out: the system Arabic font takes over.
  const ready = loaded || failed !== null;
  useEffect(() => {
    if (ready) void SplashScreen.hideAsync();
  }, [ready]);
  if (!ready) return null;
  return (
    <PersistQueryClientProvider
      client={queryClient}
      persistOptions={persistOptions}
      // What was kept from the last time is shown at once, and asked for again.
      onSuccess={() => void queryClient.invalidateQueries()}
    >
      <ThemeProvider>
        <DirectionRoot>
          <Screens />
        </DirectionRoot>
      </ThemeProvider>
    </PersistQueryClientProvider>
  );
}

function Screens() {
  const { colors } = useTheme();
  const { direction } = useI18n();
  useBackgroundWork();
  usePush();
  return (
    <LocaleProvider direction={direction}>
      <Stack
        screenOptions={{
          headerShown: false,
          contentStyle: { backgroundColor: colors.ground },
          animation:
            SCREEN[tokens.motion.screen] ?? (direction === 'rtl' ? 'slide_from_left' : 'slide_from_right'),
        }}
      >
        <Stack.Screen name="(tabs)" />
        <Stack.Protected guard={DEV_TOOLS}>
          <Stack.Screen name="gallery" />
        </Stack.Protected>
      </Stack>
    </LocaleProvider>
  );
}
