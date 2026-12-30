import { router } from 'expo-router';
import { View } from 'react-native';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { GovernorateRow } from '@/components/GovernorateRow';
import { goBack, Screen } from '@/components/Screen';
import { useI18n } from '@/i18n';
import { usePosition } from '@/state/position';
import { usePreferences } from '@/state/preferences';
import { governorates, type GovernorateCode } from '@/theme/governorates';
import { seam, space } from '@/theme/tokens';

/** Fourteen governorates, each in its own colour, craft and dish. */
export default function PlaceScreen() {
  const { t } = useI18n();
  const selected = usePreferences((s) => s.governorate);
  const update = usePreferences((s) => s.update);
  const status = usePosition((s) => s.status);
  const locate = usePosition((s) => s.locate);
  const choose = (code: GovernorateCode) => {
    update({ governorate: code });
    goBack();
  };
  const nearMe = async () => {
    const end = await locate();
    if (end === 'ok') goBack();
    if (end === 'unsupported') router.push('/unsupported');
  };
  return (
    <Screen title={t('place.title')} flush>
      <View style={{ padding: space.gutter, gap: space.md }}>
        <Button
          kind="secondary"
          icon="locate"
          label={t('feed.nearMe')}
          busy={status === 'asking'}
          onPress={() => void nearMe()}
        />
        {status === 'denied' ? <Banner kind="urgent" text={t('location.denied')} /> : null}
        {status === 'failed' ? <Banner kind="urgent" text={t('location.failed')} /> : null}
      </View>
      <View role="radiogroup" aria-label={t('place.title')} style={{ gap: seam }}>
        {governorates.map((item) => (
          <GovernorateRow
            key={item.code}
            item={item}
            selected={item.code === selected}
            onPress={() => choose(item.code)}
          />
        ))}
      </View>
    </Screen>
  );
}
