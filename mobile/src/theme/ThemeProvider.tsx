import { createContext, use, useEffect, useMemo, type PropsWithChildren } from 'react';
import { useColorScheme } from 'react-native';
import * as SystemUI from 'expo-system-ui';
import { tokens } from '@/looks';
import type { Scheme, ShellColors, Tint } from '@/looks/types';
import { usePreferences } from '@/state/preferences';
import { governorate, type Governorate } from './governorates';

export interface Theme extends Tint {
  scheme: Scheme;
  colors: ShellColors;
  gov: Governorate;
}

export function buildTheme(scheme: Scheme, gov: Governorate): Theme {
  return { scheme, colors: tokens.colors[scheme], gov, ...tokens.tint(gov.code, scheme) };
}

const ThemeContext = createContext<Theme | null>(null);

export function ThemeProvider({ children }: PropsWithChildren) {
  const system = useColorScheme();
  const mode = usePreferences((s) => s.themeMode);
  const code = usePreferences((s) => s.governorate);
  const scheme = mode === 'system' ? (system === 'dark' ? 'dark' : 'light') : mode;
  const theme = useMemo(() => buildTheme(scheme, governorate(code)), [scheme, code]);

  useEffect(() => {
    // Stops a white flash behind screens and the keyboard at night.
    SystemUI.setBackgroundColorAsync(theme.colors.ground).catch(() => {});
  }, [theme.colors.ground]);

  return <ThemeContext value={theme}>{children}</ThemeContext>;
}

/** Repaints a subtree in another governorate's colours, e.g. the governorate picker. */
export function GovernorateScope({ code, children }: PropsWithChildren<{ code: string }>) {
  const { scheme } = useTheme();
  const theme = useMemo(() => buildTheme(scheme, governorate(code)), [scheme, code]);
  return <ThemeContext value={theme}>{children}</ThemeContext>;
}

export function useTheme(): Theme {
  const theme = use(ThemeContext);
  if (!theme) throw new Error('useTheme needs a ThemeProvider above it');
  return theme;
}
