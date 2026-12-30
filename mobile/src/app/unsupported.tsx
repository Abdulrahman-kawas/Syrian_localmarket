import { router } from 'expo-router';
import { StyleSheet, View } from 'react-native';
import { Button } from '@/components/Button';
import { Icon } from '@/components/Icon';
import { parts } from '@/looks/parts';
import { Screen } from '@/components/Screen';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { usePosition } from '@/state/position';
import { useTheme } from '@/theme/ThemeProvider';
import { space } from '@/theme/tokens';

export default function UnsupportedScreen() {
  const { t, language } = useI18n();
  const { deep, onDeep } = useTheme();
  const coverage = usePosition((s) => s.coverage);
  const country = language === 'ar' ? coverage?.country_name_ar : coverage?.country_name_en;
  return (
    <Screen title={t('map.title')} flush>
      <View style={[styles.field, { backgroundColor: deep }]}>
        <Icon name="map" size={72} color={onDeep} />
      </View>
      <parts.PatternBand />
      <View style={styles.words}>
        <Txt variant="title" role="heading">
          {t('unsupported.title')}
        </Txt>
        <Txt>{country ? t('unsupported.body', { country }) : t('unsupported.bodyUnknown')}</Txt>
        <Button label={t('unsupported.browse')} onPress={() => router.dismissTo('/')} />
        <Button kind="secondary" label={t('place.title')} onPress={() => router.replace('/place')} />
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  field: { height: 150, alignItems: 'center', justifyContent: 'center' },
  words: { padding: space.gutter, gap: space.md },
});
