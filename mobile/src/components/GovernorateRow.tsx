import { useI18n } from '@/i18n';
import { parts } from '@/looks/parts';
import { GovernorateScope } from '@/theme/ThemeProvider';
import type { Governorate } from '@/theme/governorates';

interface GovernorateRowProps {
  item: Governorate;
  selected: boolean;
  onPress: () => void;
}

/** One governorate in its own colours: craft, name and dish. */
export function GovernorateRow({ item, selected, onPress }: GovernorateRowProps) {
  const { language } = useI18n();
  return (
    <GovernorateScope code={item.code}>
      <parts.GovernorateView
        item={item}
        name={item.name[language]}
        craft={item.craft[language]}
        spoken={`${item.name[language]}. ${item.dish[language]}`}
        selected={selected}
        onPress={onPress}
      />
    </GovernorateScope>
  );
}
