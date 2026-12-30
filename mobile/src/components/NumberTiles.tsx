import { Image } from 'expo-image';
import { StyleSheet, useWindowDimensions, View } from 'react-native';
import { useI18n } from '@/i18n';
import { parts } from '@/looks/parts';
import { useTheme } from '@/theme/ThemeProvider';
import { usePreferences } from '@/state/preferences';
import { radius, seam, space, type } from '@/theme/tokens';
import { arrangeTiles, leadDigit, pictos } from './pictos';
import { Press } from './Press';
import { Txt } from './Txt';

interface NumberTilesProps {
  codes: readonly string[];
  onPick: (code: string) => void;
  disabled?: boolean;
}

/** The giver's screen: nine numbers with pictures; press the one shown on the other phone. */
export function NumberTiles({ codes, onPick, disabled }: NumberTilesProps) {
  const { colors, soft, onSoft } = useTheme();
  const { t, digits } = useI18n();
  const tiles = arrangeTiles(codes);
  if (!tiles) return null;
  return (
    <View
      role="group"
      aria-label={t('finish.pickTile')}
      style={[styles.grid, { backgroundColor: colors.control, borderColor: colors.control }]}
    >
      {[0, 3, 6].map((from) => (
        <View key={from} style={styles.row}>
          {tiles.slice(from, from + 3).map((code) => {
            const { source, label } = pictos[leadDigit(code) ?? 1];
            const spoken = digits(code.split('').join(' '));
            return (
              <Press
                key={code}
                disabled={disabled}
                haptic
                onPress={() => onPick(code)}
                aria-label={t('handover.tile', { picture: t(label), number: spoken })}
                style={[styles.tile, { backgroundColor: colors.tile }]}
                pressedStyle={{ backgroundColor: soft }}
              >
                {(pressed) => (
                  <>
                    <Image source={source} style={styles.picture} />
                    <Txt variant="tile" align="center" color={pressed ? onSoft : colors.onTile}>
                      {digits(code)}
                    </Txt>
                  </>
                )}
              </Press>
            );
          })}
        </View>
      ))}
    </View>
  );
}

const LIVE_PICTURE = 76;

interface LiveNumberProps {
  code: string;
  secondsLeft: number;
  totalSeconds: number;
}

/** The receiver's screen: one huge number and its picture, readable at arm's length in the street. */
export function LiveNumber({ code, secondsLeft, totalSeconds }: LiveNumberProps) {
  const { soft, onSoft } = useTheme();
  const { t, digits, count } = useI18n();
  const { width } = useWindowDimensions();
  const arab = usePreferences((s) => s.digits) === 'arab';
  const lead = leadDigit(code);
  const stones = 12;
  // Four of the widest digits of the font must fit beside the picture. This number is never cut and never "...".
  const room = Math.min(width, 520) - space.gutter * 2 - LIVE_PICTURE - space.md;
  const fontSize = Math.floor(Math.min(type.live.fontSize, room / (4 * (arab ? 0.84 : 0.67))));
  return (
    <View style={[styles.live, { backgroundColor: soft }]}>
      <View
        accessible
        aria-label={t('handover.liveNumber', {
          number: digits(code.split('').join(' ')),
          picture: lead ? t(pictos[lead].label) : '',
        })}
        style={styles.liveMain}
      >
        {lead ? <Image source={pictos[lead].source} style={styles.livePicture} /> : null}
        <Txt
          variant="live"
          align="center"
          color={onSoft}
          style={{ fontSize, lineHeight: Math.round(fontSize * 1.25) }}
        >
          {digits(code)}
        </Txt>
      </View>
      <parts.TimeLeft
        wide
        total={stones}
        left={Math.ceil((Math.max(0, secondsLeft) / totalSeconds) * stones)}
        text={count('time.changesIn', Math.max(0, secondsLeft))}
        ink={onSoft}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  // Phone-key order in both languages.
  grid: { direction: 'ltr', gap: seam, borderTopWidth: seam, borderBottomWidth: seam },
  row: { flexDirection: 'row', gap: seam },
  tile: {
    flex: 1,
    minHeight: 116,
    alignItems: 'center',
    justifyContent: 'center',
    paddingTop: space.xs,
    borderRadius: radius.key,
  },
  picture: { width: 56, height: 56 },
  // At most 220 high, so the square below stays whole on a small phone.
  live: { paddingHorizontal: space.gutter, paddingVertical: space.md },
  liveMain: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: space.md },
  livePicture: { width: LIVE_PICTURE, height: LIVE_PICTURE },
});
