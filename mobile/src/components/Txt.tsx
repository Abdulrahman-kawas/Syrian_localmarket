import { Text, type StyleProp, type TextProps, type TextStyle } from 'react-native';
import { useI18n } from '@/i18n';
import { anchorDirection } from '@/i18n/bidi';
import { useTheme } from '@/theme/ThemeProvider';
import { type, type TypeVariant } from '@/theme/tokens';

export interface TxtProps extends Omit<TextProps, 'style'> {
  variant?: TypeVariant;
  color?: string;
  align?: 'start' | 'center' | 'end';
  strike?: boolean;
  style?: StyleProp<TextStyle>;
}

/** All text goes through here: the right font, a capped font scale and the reading direction. */
export function Txt({
  variant = 'body',
  color,
  align = 'start',
  strike,
  style,
  children,
  ...rest
}: TxtProps) {
  const { colors } = useTheme();
  const { direction } = useI18n();
  const { max, ...font } = type[variant];
  return (
    <Text
      maxFontSizeMultiplier={max}
      {...rest}
      style={[
        font,
        {
          color: color ?? colors.ink,
          textAlign: align,
          writingDirection: direction,
          fontVariant: ['tabular-nums'],
          textDecorationLine: strike ? 'line-through' : 'none',
        },
        style,
      ]}
    >
      {typeof children === 'string' ? anchorDirection(children, direction) : children}
    </Text>
  );
}
