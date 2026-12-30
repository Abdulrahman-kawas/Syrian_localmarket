import { StyleSheet, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { useI18n } from '@/i18n';
import { jointEdge } from './jointPath';

interface JointProps {
  height: number;
  depth: number;
  color: string;
}

/** A tongue of `color` that reaches from the start side into whatever lies on its end side. */
export function Joint({ height, depth, color }: JointProps) {
  const { direction } = useI18n();
  const width = Math.ceil(depth * 1.1);
  return (
    <View
      aria-hidden
      style={[styles.joint, { width, height, transform: [{ scaleX: direction === 'rtl' ? -1 : 1 }] }]}
    >
      <Svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
        <Path d={`M0 0${jointEdge(height, depth)}H0Z`} fill={color} />
      </Svg>
    </View>
  );
}

const styles = StyleSheet.create({ joint: { pointerEvents: 'none' } });
