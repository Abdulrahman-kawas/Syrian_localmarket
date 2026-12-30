import { View } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { useI18n } from '@/i18n';
import { useTheme } from '@/theme/ThemeProvider';
import { directional, icons, type IconName } from './icons';

export interface IconProps {
  name: IconName;
  size?: number;
  color?: string;
}

/** Decorative by design: the control around it carries the spoken label. */
export function Icon({ name, size = 24, color }: IconProps) {
  const { colors } = useTheme();
  const { direction } = useI18n();
  const flip = direction === 'rtl' && directional.has(name);
  return (
    <View
      aria-hidden
      style={{ width: size, height: size, pointerEvents: 'none', transform: [{ scaleX: flip ? -1 : 1 }] }}
    >
      <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
        <Path d={icons[name]} stroke={color ?? colors.ink} strokeWidth={2} strokeMiterlimit={10} />
      </Svg>
    </View>
  );
}
