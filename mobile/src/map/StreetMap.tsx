import { lazy, Suspense, useState } from 'react';
import { Platform, StyleSheet, View } from 'react-native';
import { Loading } from '@/components/Loading';
import { useI18n } from '@/i18n';
import type { Point } from '@/api/types';
import type { Look, Viewed } from './MapCanvas';
import type { Pins } from './pins';
import type { Under } from './under';
import { useTheme } from '@/theme/ThemeProvider';
import { type } from '@/theme/tokens';
import { useMapLook } from './useMapLook';

// The engine is large and most visits never open a map.
const MapCanvas = lazy(() => import('./MapCanvas'));

interface StreetMapProps {
  /** Read aloud. */
  label?: string;
  look: Look;
  pins: Pins;
  me: Point | null;
  onMove: (view: Viewed) => void;
  onPlace?: (keys: string[] | null) => void;
  /** Drawn in colour. */
  street?: string | null;
  onStreet?: (name: string, at: Point) => void;
  /** With this the map says which streets lie under its middle. */
  onUnder?: (under: Under) => void;
  onFail: () => void;
}

/** The street map in the app's own colours. On phones it lives in a web view, so everything crosses as plain data. */
export function StreetMap({
  label,
  look,
  pins,
  me,
  street = null,
  onMove,
  onPlace,
  onStreet,
  onUnder,
  onFail,
}: StreetMapProps) {
  const { t, direction, language } = useI18n();
  const { colors } = useTheme();
  const { drawing, attribution, pinColors, fonts } = useMapLook();
  // Another language or theme makes a new map, which goes on where the old one was.
  const key = `${language} ${colors.ground} ${pinColors.sale}`;
  const [seen, setSeen] = useState<Viewed | null>(null);
  const [begin, setBegin] = useState<{ key: string; view: Viewed | null }>({ key, view: null });
  if (begin.key !== key) setBegin({ key, view: seen });
  return (
    <View style={styles.fill}>
      <Suspense fallback={<Loading text={t('map.loading')} />}>
        <MapCanvas
          key={key}
          begin={begin.view}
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
          label={label ?? t('map.title')}
          // Across the web view's border only promises travel.
          onMove={async (view) => {
            setSeen(view);
            onMove(view);
          }}
          onPlace={async (keys) => onPlace?.(keys)}
          turns={Platform.OS === 'web' && !onUnder}
          street={street}
          onStreet={async (name, at) => onStreet?.(name, at)}
          reading={onUnder !== undefined}
          onUnder={async (under) => onUnder?.(under)}
          onFail={async () => onFail()}
        />
      </Suspense>
    </View>
  );
}

const styles = StyleSheet.create({ fill: { flex: 1 } });
