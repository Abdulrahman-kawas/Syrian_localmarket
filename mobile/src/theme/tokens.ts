import { tokens } from '@/looks';

/** The measures of the chosen look. Colours come from `useTheme()`, because they follow theme and governorate. */
export const {
  space,
  size,
  radius,
  border,
  seam,
  elevation,
  motion,
  type,
  home,
  filters,
  nightImageOpacity,
} = tokens;
export type { TypeVariant } from '@/looks/types';

/** The scannable square is black on white in every look and theme: cameras need it. */
export const QR_DARK = '#000000';
export const QR_LIGHT = '#FFFFFF';
