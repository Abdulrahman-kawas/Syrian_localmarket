import { StyleSheet, View } from 'react-native';
import { useTheme } from '@/theme/ThemeProvider';
import { space } from '@/theme/tokens';
import { Icon } from './Icon';
import { Txt } from './Txt';

/** The line under a question: how to answer it, or what is wrong with the answer. */
export function FieldNote({ id, hint, error }: { id?: string; hint?: string; error?: string }) {
  const { colors } = useTheme();
  const text = error ?? hint;
  if (!text) return null;
  return (
    <View nativeID={id} style={styles.note} aria-live={error ? 'polite' : undefined}>
      {error ? <Icon name="alert" size={18} color={colors.danger} /> : null}
      <Txt variant="meta" color={error ? colors.danger : colors.inkSoft} style={styles.text}>
        {text}
      </Txt>
    </View>
  );
}

const styles = StyleSheet.create({
  note: { flexDirection: 'row', gap: space.xs, alignItems: 'center' },
  text: { flexShrink: 1 },
});
