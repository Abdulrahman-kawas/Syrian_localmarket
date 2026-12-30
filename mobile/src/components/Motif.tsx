import { Image } from 'expo-image';
import { StyleSheet, View } from 'react-native';
import { useTheme } from '@/theme/ThemeProvider';

export const MOTIF_TILE = 63;

interface MotifProps {
  columns: number;
  rows: number;
  color?: string;
}

/** A panel of the governorate's own pattern. Decorative: hidden from screen readers. */
export function Motif({ columns, rows, color }: MotifProps) {
  const { gov, pattern } = useTheme();
  return (
    <View aria-hidden style={[styles.panel, { width: columns * MOTIF_TILE, height: rows * MOTIF_TILE }]}>
      {Array.from({ length: columns * rows }, (_, i) => (
        <Image key={i} source={gov.motif} style={styles.tile} tintColor={color ?? pattern} />
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  // The pattern is a picture, not text: it keeps one direction in both languages.
  panel: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    direction: 'ltr',
    overflow: 'hidden',
    pointerEvents: 'none',
  },
  tile: { width: MOTIF_TILE, height: MOTIF_TILE },
});
