import { useFocusEffect } from 'expo-router';
import { useCallback } from 'react';
import { useI18n } from '@/i18n';
import brand from '../brand.json';

const HOME = `${brand.name} | ${brand.nameLatin}`;

/** The browser's tab and history say which page this is, and a screen reader hears it. */
export function usePageTitle(title: string): void {
  const name = useI18n().language === 'ar' ? brand.name : brand.nameLatin;
  useFocusEffect(
    useCallback(() => {
      document.title = title ? `${title} | ${name}` : HOME;
      return () => {
        document.title = HOME;
      };
    }, [title, name]),
  );
}
