import { Image } from 'expo-image';
import { StyleSheet, View } from 'react-native';
import { useI18n } from '@/i18n';
import { useTheme } from '@/theme/ThemeProvider';
import { nightImageOpacity, radius, space } from '@/theme/tokens';
import { Button } from './Button';
import { parts } from '@/looks/parts';
import { Txt } from './Txt';

interface EmptyProps {
  title: string;
  body: string;
  action?: { label: string; onPress: () => void };
}

/** Nothing here yet: the governorate's own dish on its own colour, and one thing to do. */
export function Empty({ title, body, action }: EmptyProps) {
  const { gov, colors, plate, scheme } = useTheme();
  const { language } = useI18n();
  return (
    <View style={styles.empty}>
      <View aria-hidden style={[styles.plate, { backgroundColor: plate }]}>
        <Image
          source={gov.dishImage}
          style={[styles.dish, { opacity: scheme === 'dark' ? nightImageOpacity : 1 }]}
        />
        <parts.PatternBand />
      </View>
      <Txt variant="meta" color={colors.inkSoft} align="center">
        {gov.dish[language]}
      </Txt>
      <Txt variant="title" align="center">
        {title}
      </Txt>
      <Txt align="center" color={colors.inkSoft}>
        {body}
      </Txt>
      {action ? <Button kind="secondary" label={action.label} onPress={action.onPress} /> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  empty: { padding: space.gutter, gap: space.sm },
  plate: {
    alignItems: 'center',
    gap: space.lg,
    paddingTop: space.lg,
    marginBottom: space.xs,
    borderRadius: radius.card,
    overflow: 'hidden',
  },
  dish: { width: 132, height: 132 },
});
