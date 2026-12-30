import { useI18n, type StringKey } from '@/i18n';
import { parts } from '@/looks/parts';
import type { IconName } from './icons';

export interface Tab {
  name: string;
  label: StringKey;
  /** Read aloud instead, where the label is only one word. */
  full?: StringKey;
  icon: IconName;
  badge?: number;
}
interface TabBarProps {
  tabs: readonly Tab[];
  current: string;
  onPress: (name: string) => void;
  rail?: boolean;
}

export function TabBar({ tabs, current, onPress, rail = false }: TabBarProps) {
  const { t, number } = useI18n();
  return (
    <parts.TabBar
      current={current}
      onPress={onPress}
      rail={rail}
      tabs={tabs.map(({ name, label, full = label, icon, badge }) => ({
        name,
        icon,
        label: t(label),
        spoken: badge ? `${t(full)}, ${number(badge)}` : t(full),
        badge: badge ? number(Math.min(badge, 99)) : null,
      }))}
    />
  );
}
