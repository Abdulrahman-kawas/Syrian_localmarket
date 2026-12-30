import { createContext, use, useEffect, useMemo, useState, type PropsWithChildren } from 'react';
import { createI18n, type I18n, type Language } from './create';

export type { I18n, Language, StringKey } from './create';

const STORED = 'admin.language';
const Context = createContext<(I18n & { setLanguage: (language: Language) => void }) | null>(null);

export function LanguageProvider({ children }: PropsWithChildren) {
  const [language, setLanguage] = useState<Language>(() =>
    localStorage.getItem(STORED) === 'en' ? 'en' : 'ar',
  );
  useEffect(() => {
    localStorage.setItem(STORED, language);
    document.documentElement.lang = language;
    document.documentElement.dir = language === 'ar' ? 'rtl' : 'ltr';
  }, [language]);
  const value = useMemo(() => ({ ...createI18n(language), setLanguage }), [language]);
  return <Context value={value}>{children}</Context>;
}

export function useI18n() {
  const value = use(Context);
  if (!value) throw new Error('useI18n needs a LanguageProvider');
  return value;
}
