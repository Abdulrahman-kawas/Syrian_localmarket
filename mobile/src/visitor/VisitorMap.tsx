import { Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { usePublicMap } from '@/api/queries';
import { Loading } from '@/components/Loading';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { SyriaMap } from '@/map/SyriaMap';
import { usePreferences } from '@/state/preferences';
import { governorates, type GovernorateCode } from '@/theme/governorates';
import { GovernorateScope, useTheme } from '@/theme/ThemeProvider';
import { border, radius, size, space } from '@/theme/tokens';

/** Where there is something: fourteen governorates with their number of offers, on the map and as a list. */
export function VisitorMap({ onChosen }: { onChosen?: () => void }) {
  const { t } = useI18n();
  const { colors } = useTheme();
  const selected = usePreferences((s) => s.governorate);
  const update = usePreferences((s) => s.update);
  const map = usePublicMap();
  if (!map.data) return <Loading error={map.error} onRetry={() => void map.refetch()} />;
  const offers = Object.fromEntries(map.data.items.map((item) => [item.governorate, item.offers]));
  const choose = (code: GovernorateCode) => {
    update({ governorate: code });
    onChosen?.();
  };
  return (
    <ScrollView contentContainerStyle={styles.page}>
      <View style={styles.map}>
        <SyriaMap offers={offers} selected={selected} onPress={choose} />
      </View>
      <View role="radiogroup" aria-label={t('place.title')} style={styles.list}>
        {governorates.map(({ code }) => (
          <GovernorateScope key={code} code={code}>
            <Place offers={offers[code] ?? 0} on={code === selected} onPress={() => choose(code)} />
          </GovernorateScope>
        ))}
      </View>
      <Txt variant="meta" color={colors.inkSoft}>
        {t('visitor.outlines')}
      </Txt>
    </ScrollView>
  );
}

function Place({ offers, on, onPress }: { offers: number; on: boolean; onPress: () => void }) {
  const { gov, deep, colors, accent } = useTheme();
  const { count, language, t } = useI18n();
  return (
    <Pressable
      role="radio"
      aria-checked={on}
      onPress={onPress}
      style={({ pressed }) => [
        styles.place,
        { borderColor: on ? accent : colors.line, backgroundColor: pressed ? colors.pressed : colors.raised },
        on && styles.on,
      ]}
    >
      <View style={[styles.swatch, { backgroundColor: deep }]} />
      <View style={styles.words}>
        <Txt variant="bodyBold" numberOfLines={1}>
          {gov.name[language]}
        </Txt>
        <Txt variant="meta" color={colors.inkSoft} numberOfLines={1}>
          {offers > 0 ? count('map.offers', offers) : t('visitor.none')}
        </Txt>
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  page: { padding: space.gutter, gap: space.lg },
  map: { width: '100%', maxWidth: 620, alignSelf: 'center' },
  list: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  place: {
    flexGrow: 1,
    flexBasis: 150,
    minHeight: size.touch,
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.sm,
    paddingHorizontal: space.sm,
    paddingVertical: space.xs,
    borderWidth: border.control,
    borderRadius: radius.control,
  },
  on: { borderWidth: border.selected, padding: space.sm + border.control - border.selected },
  swatch: { width: 14, alignSelf: 'stretch', borderRadius: radius.tag },
  words: { flex: 1, minWidth: 0 },
});
