import { create } from 'zustand';
import { isGovernorateCode, type GovernorateCode } from '@/theme/governorates';
import { kv } from './kv';

export type Language = 'ar' | 'en';
export type ThemeMode = 'system' | 'light' | 'dark';
export type Digits = 'latn' | 'arab';

export interface PreferenceValues {
  language: Language;
  themeMode: ThemeMode;
  digits: Digits;
  governorate: GovernorateCode;
}

interface Preferences extends PreferenceValues {
  update: (values: Partial<PreferenceValues>) => void;
}

const KEY = 'preferences.v1';
export const defaults: PreferenceValues = {
  language: 'ar',
  themeMode: 'system',
  digits: 'latn',
  governorate: 'SY-DI',
};

/** Accepts only values this version understands; anything else falls back to its default. */
export function parsePreferences(raw: string | null): PreferenceValues {
  let saved: Record<string, unknown> = {};
  try {
    const parsed: unknown = raw ? JSON.parse(raw) : {};
    if (parsed && typeof parsed === 'object') saved = parsed as Record<string, unknown>;
  } catch {
    // Corrupt value: start from the defaults.
  }
  const oneOf = <T extends string>(value: unknown, allowed: readonly T[], fallback: T): T =>
    allowed.includes(value as T) ? (value as T) : fallback;
  return {
    language: oneOf(saved.language, ['ar', 'en'], defaults.language),
    themeMode: oneOf(saved.themeMode, ['system', 'light', 'dark'], defaults.themeMode),
    digits: oneOf(saved.digits, ['latn', 'arab'], defaults.digits),
    governorate: isGovernorateCode(saved.governorate) ? saved.governorate : defaults.governorate,
  };
}

export const usePreferences = create<Preferences>((set, get) => ({
  ...parsePreferences(kv.get(KEY)),
  update: (values) => {
    set(values);
    const { language, themeMode, digits, governorate } = get();
    kv.set(KEY, JSON.stringify({ language, themeMode, digits, governorate }));
  },
}));
