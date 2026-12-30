import { StyleSheet, View } from 'react-native';
import type { Trust } from '@/api/types';
import { useI18n } from '@/i18n';
import { trustWords } from '@/lib/trust';
import { parts } from '@/looks/parts';
import { useTheme } from '@/theme/ThemeProvider';
import { space } from '@/theme/tokens';
import { Txt } from './Txt';

/** The full line beside a name: checked or not, how many dealings with how many people, and whether it is an alias. */
export function TrustLine({ trust }: { trust: Trust }) {
  const i18n = useI18n();
  const { colors } = useTheme();
  const { mark, label, numbers, alias } = trustWords(trust, i18n);
  return (
    <View style={styles.line}>
      {mark && label ? (
        <View style={styles.mark}>
          <parts.TrustMark kind={mark} />
          <Txt variant="metaBold" color={mark === 'verified' ? colors.ink : colors.inkSoft}>
            {label}
          </Txt>
        </View>
      ) : null}
      <Txt variant="meta" color={colors.inkSoft} style={styles.text}>
        {i18n.list([numbers, alias])}
      </Txt>
    </View>
  );
}

const styles = StyleSheet.create({
  line: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', columnGap: space.sm },
  mark: { flexDirection: 'row', alignItems: 'center', gap: space.xs },
  text: { flexShrink: 1 },
});
