import { useEffect, type PropsWithChildren } from 'react';
import { View, type ViewProps } from 'react-native';
import { useI18n } from '@/i18n';

/** react-native-web resolves start/end from the `dir` attribute, which the native types do not know. */
const DirView = View as React.ComponentType<ViewProps & { dir: 'rtl' | 'ltr' }>;

export function DirectionRoot({ children }: PropsWithChildren) {
  const { direction, language } = useI18n();
  useEffect(() => {
    document.documentElement.dir = direction;
    document.documentElement.lang = language;
  }, [direction, language]);
  return (
    <DirView dir={direction} style={{ flex: 1 }}>
      {children}
    </DirView>
  );
}
