import { useI18n, type StringKey } from '@/i18n';
import { parts } from '@/looks/parts';
import type { IconName } from './icons';

export interface Tab {
  name: string;
  label: StringKey;
  icon: IconName;
  badge?: number;
}
interface TabBarProps {
  tabs: readonly Tab[];
  current: string;
  onPress: (name: string) => void;
}

export function TabBar({ tabs, current, onPress }: TabBarProps) {
  const { t, number } = useI18n();
  return (
    <parts.TabBar
      current={current}
      onPress={onPress}
      tabs={tabs.map(({ name, label, icon, badge }) => ({
        name,
        icon,
        label: t(label),
        spoken: badge ? `${t(label)}, ${number(badge)}` : t(label),
        badge: badge ? number(Math.min(badge, 99)) : null,
      }))}
    />
  );
}
