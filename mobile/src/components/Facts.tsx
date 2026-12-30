import type { ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';
import { useTheme } from '@/theme/ThemeProvider';
import { border, space } from '@/theme/tokens';
import { Txt } from './Txt';

export interface Fact {
  label: string;
  value: ReactNode;
  tone?: 'urgent' | 'danger';
}

/** Label and value, one course each. Entries that are false or null are left out. */
export function Facts({ facts }: { facts: (Fact | null | false)[] }) {
  const { colors } = useTheme();
  return (
    <View>
      {facts
        .filter((fact): fact is Fact => Boolean(fact))
        .map((fact) => (
          <View key={fact.label} style={[styles.fact, { borderColor: colors.line }]}>
            <Txt color={colors.inkSoft} style={styles.label}>
              {fact.label}
            </Txt>
            {typeof fact.value === 'string' ? (
              <Txt variant="bodyBold" color={fact.tone ? colors[fact.tone] : colors.ink} style={styles.value}>
                {fact.value}
              </Txt>
            ) : (
              <View style={styles.value}>{fact.value}</View>
            )}
          </View>
        ))}
    </View>
  );
}

const styles = StyleSheet.create({
  fact: { flexDirection: 'row', gap: space.md, paddingVertical: space.sm, borderTopWidth: border.hairline },
  label: { width: '31%' },
  value: { flex: 1, minWidth: 0 },
});
