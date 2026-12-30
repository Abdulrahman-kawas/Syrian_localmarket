import { StyleSheet, View } from 'react-native';
import { Screen } from '@/components/Screen';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { useTheme } from '@/theme/ThemeProvider';
import { border, space } from '@/theme/tokens';

const PARTS = ['account', 'handover', 'taken', 'place', 'talk', 'names', 'market', 'never'] as const;

/** What the app keeps, why, and who sees it: in the words of docs/CONTRACT.md 14.5, for anybody to read. */
export default function StoredScreen() {
  const { t } = useI18n();
  const { colors } = useTheme();
  return (
    <Screen title={t('stored.title')}>
      <Txt>{t('stored.intro')}</Txt>
      {PARTS.map((part) => (
        <View key={part} style={[styles.part, { borderColor: colors.line }]}>
          <Txt variant="heading" role="heading">
            {t(`stored.${part}.title`)}
          </Txt>
          <Txt>{t(`stored.${part}.body`)}</Txt>
        </View>
      ))}
    </Screen>
  );
}

const styles = StyleSheet.create({
  part: { gap: space.xs, paddingTop: space.md, borderTopWidth: border.hairline },
});
