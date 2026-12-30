import { useIsFocused } from 'expo-router';
import { useState, type ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';
import { useTheme } from '@/theme/ThemeProvider';
import { border } from '@/theme/tokens';
import { useWide } from '@/theme/wide';

const LIST = 460;

/** A list, and on a wide window a map beside it. A map is heavy: made only when this page is really looked at. */
export function Beside({ children, map }: { children: ReactNode; map: () => ReactNode }) {
  const wide = useWide();
  const { colors } = useTheme();
  // Whoever opens a link to another page has this one waiting underneath.
  const focused = useIsFocused();
  const [seen, setSeen] = useState(focused);
  if (focused && !seen) setSeen(true);
  // The list keeps its place in the tree, so that turning a tablet does not lose where one was.
  return (
    <View style={styles.row}>
      <View style={wide ? [styles.list, { borderColor: colors.line }] : styles.fill}>{children}</View>
      {wide ? <View style={styles.fill}>{seen ? map() : null}</View> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flex: 1, flexDirection: 'row' },
  fill: { flex: 1 },
  list: { width: LIST, borderEndWidth: border.hairline },
});
