import { useMemo } from 'react';
import { useConfigQuery } from '@/api/queries';
import { useI18n } from '@/i18n';
import { tokens } from '@/looks';
import { useTheme } from '@/theme/ThemeProvider';
import { radius, type } from '@/theme/tokens';
import type { PinColors } from './pins';
import { mapStyle } from './style';

/** The street map and its pins in the colours of the look, the theme and the governorate. */
export function useMapLook() {
  const { scheme, colors, deep, onDeep, soft, onSoft, accent } = useTheme();
  const { language } = useI18n();
  const config = useConfigQuery();
  const map = config.data?.map;
  // undefined: not known yet. null: there is no street map, only the sketch.
  const tiles = map ? (map.provider === 'none' ? null : map.tilejson_url) : config.isError ? null : undefined;

  const drawing = useMemo(
    () =>
      mapStyle({
        tiles: tiles ?? null,
        colors: tokens.map[scheme],
        language,
        fonts: { regular: type.metaBold.fontFamily, bold: type.heading.fontFamily },
        accent,
      }),
    [tiles, scheme, language, accent],
  );
  const pinColors = useMemo<PinColors>(
    () => ({
      sale: deep,
      onSale: onDeep,
      free: soft,
      onFree: onSoft,
      idle: colors.inkSoft,
      onIdle: colors.raised,
      edge: colors.raised,
      selected: colors.ink,
      radius: radius.control,
      fonts: { digits: type.heading.fontFamily, name: type.metaBold.fontFamily },
      name: colors.ink,
      halo: tokens.map[scheme].land,
    }),
    [deep, onDeep, soft, onSoft, colors, scheme],
  );
  return { tiles, attribution: map?.attribution ?? '', drawing, pinColors, fonts: tokens.fonts };
}
