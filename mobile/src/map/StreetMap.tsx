import { lazy, Suspense } from 'react';
import { StyleSheet, View } from 'react-native';
import { Loading } from '@/components/Loading';
import { useI18n } from '@/i18n';
import type { Point } from '@/api/types';
import type { Look, Viewed } from './MapCanvas';
import type { Pins } from './pins';
import { useTheme } from '@/theme/ThemeProvider';
import { type } from '@/theme/tokens';
import { useMapLook } from './useMapLook';

// The engine is large and most visits never open a map.
const MapCanvas = lazy(() => import('./MapCanvas'));

interface StreetMapProps {
  look: Look;
  pins: Pins;
  me: Point | null;
  onMove: (view: Viewed) => void;
  onPlace: (keys: string[] | null) => void;
  onFail: () => void;
}

/** The street map in the app's own colours. On phones it lives in a web view, so everything crosses as plain data. */
export function StreetMap({ look, pins, me, onMove, onPlace, onFail }: StreetMapProps) {
  const { t, direction, language } = useI18n();
  const { colors } = useTheme();
  const { drawing, attribution, pinColors, fonts } = useMapLook();
  return (
    <View style={styles.fill}>
      <Suspense fallback={<Loading text={t('map.loading')} />}>
        <MapCanvas
          key={`${language} ${colors.ground} ${pinColors.sale}`}
          dom={{ style: styles.fill, scrollEnabled: false, overScrollMode: 'never' }}
          drawing={drawing}
          fonts={fonts}
          attribution={attribution}
          look={look}
          pins={pins}
          pinColors={pinColors}
          me={me}
          note={{
            ground: colors.raised,
            ink: colors.inkSoft,
            font: type.meta.fontFamily,
            corner: direction === 'rtl' ? 'bottom-right' : 'bottom-left',
          }}
          label={t('map.title')}
          // Across the web view's border only promises travel.
          onMove={async (view) => onMove(view)}
          onPlace={async (keys) => onPlace(keys)}
          onFail={async () => onFail()}
        />
      </Suspense>
    </View>
  );
}

const styles = StyleSheet.create({ fill: { flex: 1 } });
