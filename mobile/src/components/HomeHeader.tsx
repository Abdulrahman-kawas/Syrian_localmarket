import { useI18n } from '@/i18n';
import { parts } from '@/looks/parts';
import type { HomeHeaderProps } from '@/looks/types';
import { useTheme } from '@/theme/ThemeProvider';

export function HomeHeader(props: Omit<HomeHeaderProps, 'governorate'>) {
  const { gov } = useTheme();
  const { language } = useI18n();
  return <parts.HomeHeader {...props} governorate={gov.name[language]} />;
}
