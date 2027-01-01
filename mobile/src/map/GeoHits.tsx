import { useQuery } from '@tanstack/react-query';
import { StyleSheet, View } from 'react-native';
import { api } from '@/api/endpoints';
import type { GeoHit, Point } from '@/api/types';
import { Icon } from '@/components/Icon';
import { Press } from '@/components/Press';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { areaName } from '@/lib/describe';
import { governorate } from '@/theme/governorates';
import { useTheme } from '@/theme/ThemeProvider';
import { border, size, space } from '@/theme/tokens';

const ICONS = { place: 'pin', street: 'directions', shop: 'shop' } as const;
/** How close to go: a whole quarter, a street, one door. */
export const ZOOMS = { place: 15, street: 17, shop: 18 } as const;

/** Quarters, streets and shops by name. */
export function useGeoHits(words: string, near: Point, enabled = true) {
  // The search is about names. A step of the map does not start it again.
  const from = { lat: Math.round(near.lat * 10) / 10, lng: Math.round(near.lng * 10) / 10 };
  return useQuery({
    queryKey: ['geo', words, from],
    queryFn: ({ signal }) => api.geoSearch(words, from, signal),
    enabled: enabled && words.length >= 2,
    gcTime: 5 * 60_000,
  });
}

export function GeoHits({ hits, onHit }: { hits: readonly GeoHit[]; onHit: (hit: GeoHit) => void }) {
  const i18n = useI18n();
  const { colors, accent } = useTheme();
  return (
    <View role="list">
      {hits.map((hit) => {
        const area = areaName(hit.area, i18n);
        const name = (i18n.language === 'en' && hit.name_en) || hit.name_ar;
        const town = governorate(hit.governorate).name[i18n.language];
        return (
          <Press
            key={`${hit.type} ${hit.id}`}
            onPress={() => onHit(hit)}
            style={[styles.hit, { borderColor: colors.line, backgroundColor: colors.ground }]}
            pressedStyle={{ backgroundColor: colors.pressed }}
          >
            <Icon name={ICONS[hit.type]} size={20} color={accent} />
            <View style={styles.words}>
              <Txt variant="bodyBold" numberOfLines={1}>
                {name}
              </Txt>
              <Txt variant="meta" color={colors.inkSoft} numberOfLines={1}>
                {i18n.list([...new Set([area, town])].filter((part) => part !== name))}
              </Txt>
            </View>
          </Press>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  hit: {
    minHeight: size.touch,
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.sm,
    paddingHorizontal: space.gutter,
    paddingVertical: space.xs,
    borderBottomWidth: border.hairline,
  },
  words: { flex: 1, minWidth: 0 },
});
