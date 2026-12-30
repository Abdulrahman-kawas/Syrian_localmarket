import { useEffect, type PropsWithChildren } from 'react';
import { I18nManager, View } from 'react-native';
import { useI18n } from '@/i18n';

/**
 * Lays the whole app out in the direction of the chosen language, at once and without a restart. The native
 * flag is stored as well, so system pieces (keyboard bar, date picker) agree from the next start.
 */
export function DirectionRoot({ children }: PropsWithChildren) {
  const { direction } = useI18n();
  useEffect(() => {
    I18nManager.allowRTL(direction === 'rtl');
    I18nManager.forceRTL(direction === 'rtl');
  }, [direction]);
  return <View style={{ flex: 1, direction }}>{children}</View>;
}
