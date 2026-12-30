import QRCode from 'qrcode';
import { PixelRatio, StyleSheet, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { QR_DARK, QR_LIGHT } from '@/theme/tokens';

/** Black on white in both themes, with the quiet border scanners need. One path: quick to redraw each minute. */
export function QrSquare({ text, size: wanted, label }: { text: string; size: number; label: string }) {
  const { modules } = QRCode.create(text, { errorCorrectionLevel: 'M' });
  const count = modules.size;
  let path = '';
  for (let y = 0; y < count; y++) {
    for (let x = 0; x < count; x++) {
      if (!modules.data[y * count + x]) continue;
      let run = 1;
      while (x + run < count && modules.data[y * count + x + run]) run++;
      path += `M${x} ${y}h${run}v1h-${run}z`;
      x += run;
    }
  }
  const quiet = 4;
  const box = count + quiet * 2;
  // Whole screen pixels per module: soft edges are what makes old cameras fail.
  const size = (Math.floor((wanted / box) * PixelRatio.get()) / PixelRatio.get()) * box;
  return (
    <View accessible role="img" aria-label={label} style={[styles.square, { width: size, height: size }]}>
      <Svg width={size} height={size} viewBox={`${-quiet} ${-quiet} ${box} ${box}`}>
        <Path d={path} fill={QR_DARK} />
      </Svg>
    </View>
  );
}

// A picture for machines: it must not be mirrored in Arabic.
const styles = StyleSheet.create({ square: { backgroundColor: QR_LIGHT, direction: 'ltr' } });
