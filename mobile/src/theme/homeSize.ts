import { useWindowDimensions } from 'react-native';
import { filters, home, type, type TypeVariant } from './tokens';

/** A line of text as high as the phone's text size makes it. */
const line = (variant: TypeVariant, scale: number) =>
  Math.round(type[variant].lineHeight * Math.min(Math.max(scale, 1), type[variant].max));

/** The head of the home screen has fixed heights, because the list runs under it. They follow the text size. */
export function homeSize(scale: number): { open: number; closed: number; filters: number } {
  const closed = home.closed + line('place', scale) - type.place.lineHeight;
  return {
    closed,
    open: closed + Math.max(home.open - home.closed, line('metaBold', scale) * 2 + 4),
    filters: Math.max(filters, line('bodyBold', scale) + 12),
  };
}
export const useHomeSize = () => homeSize(useWindowDimensions().fontScale);
