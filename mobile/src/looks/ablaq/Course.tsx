import { StyleSheet, useWindowDimensions, View } from 'react-native';
import { Motif, MOTIF_TILE } from '@/components/Motif';
import { useTheme } from '@/theme/ThemeProvider';

const BLOCK = 26;

/** The striped stone course under a header, in the two colours of the governorate. */
export function StripedCourse({ height = 8 }: { height?: number }) {
  const { deep, soft } = useTheme();
  const { width } = useWindowDimensions();
  return (
    <View aria-hidden style={[styles.strip, { height, backgroundColor: deep }]}>
      {Array.from({ length: Math.ceil(width / BLOCK) }, (_, i) => (
        <View key={i} style={[styles.block, { backgroundColor: i % 2 ? deep : soft }]} />
      ))}
    </View>
  );
}

export const Edge = () => <StripedCourse height={4} />;

export function PatternBand({ height = 28 }: { height?: number }) {
  const { deep } = useTheme();
  const { width } = useWindowDimensions();
  return (
    <View aria-hidden style={[styles.band, { height, backgroundColor: deep }]}>
      <Motif columns={Math.ceil(width / MOTIF_TILE)} rows={1} />
    </View>
  );
}

const styles = StyleSheet.create({
  strip: { flexDirection: 'row', overflow: 'hidden', pointerEvents: 'none' },
  block: { width: BLOCK, height: '100%', flexShrink: 0 },
  band: { alignSelf: 'stretch', overflow: 'hidden' },
});
