import { useState, type ReactNode } from 'react';
import {
  Platform,
  Pressable,
  type FocusEvent,
  type PressableProps,
  type StyleProp,
  type ViewStyle,
} from 'react-native';
import { useTheme } from '@/theme/ThemeProvider';
import { tapHaptic } from './haptics';

interface PressProps extends Omit<PressableProps, 'style' | 'children'> {
  style?: StyleProp<ViewStyle>;
  /** Shown the instant the finger lands; there is no fade. */
  pressedStyle?: StyleProp<ViewStyle>;
  focusStyle?: StyleProp<ViewStyle>;
  haptic?: boolean;
  children: ReactNode | ((pressed: boolean) => ReactNode);
}

/** In a browser a click also focuses; the ring is for those who arrived without one. */
const cameByKey = (event: FocusEvent): boolean =>
  Platform.OS !== 'web' || (event.currentTarget as unknown as HTMLElement).matches(':focus-visible');

/** Keyboards and switch controls see where they are: a ring in the accent unless `focusStyle` says otherwise. */
export function Press({ style, pressedStyle, focusStyle, haptic, onPress, children, ...rest }: PressProps) {
  const { accent } = useTheme();
  const [focused, setFocused] = useState(false);
  const ring = focusStyle ?? {
    outlineWidth: 3,
    outlineColor: accent,
    outlineOffset: 2,
    outlineStyle: 'solid',
  };
  return (
    <Pressable
      role="button"
      unstable_pressDelay={0}
      {...rest}
      onFocus={(event) => {
        setFocused(cameByKey(event));
        rest.onFocus?.(event);
      }}
      onBlur={(event) => {
        setFocused(false);
        rest.onBlur?.(event);
      }}
      onPress={(event) => {
        if (haptic) tapHaptic();
        onPress?.(event);
      }}
      style={({ pressed }) => [style, pressed && pressedStyle, focused && ring]}
    >
      {({ pressed }) => (typeof children === 'function' ? children(pressed) : children)}
    </Pressable>
  );
}
