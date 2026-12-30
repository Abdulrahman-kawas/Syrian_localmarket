import { useMutation } from '@tanstack/react-query';
import { router } from 'expo-router';
import { StyleSheet, View } from 'react-native';
import { useI18n } from '@/i18n';
import { usePickedPlace } from '@/state/pickedPlace';
import { askPosition } from '@/state/position';
import { space } from '@/theme/tokens';
import { Banner } from './Banner';
import { Button } from './Button';
import { LocationProblem } from './LocationProblem';
import { Txt } from './Txt';

/** Where the food will be handed over, or where the shop stands: a point on the map, or here and now. */
export function PlaceField({ hint, error }: { hint?: string; error?: string }) {
  const { t } = useI18n();
  const { at, set } = usePickedPlace();
  const here = useMutation({
    mutationFn: async () => {
      const answer = await askPosition();
      if (typeof answer === 'string') throw new Error(answer);
      set(answer.at);
    },
  });
  return (
    <View style={styles.box}>
      <Txt variant="bodyBold">{t('post.location')}</Txt>
      {at ? <Banner kind="ok" icon="pin" text={t('post.location.set')} /> : null}
      {here.error ? (
        <LocationProblem kind="error" denied={here.error.message === 'denied'} />
      ) : error && !at ? (
        <Banner kind="error" text={error} />
      ) : null}
      <Button
        kind="secondary"
        icon="map"
        label={t(at ? 'pick.change' : 'post.location.map')}
        onPress={() => router.push('/pick-place')}
      />
      {at ? null : (
        <Button
          kind="secondary"
          icon="locate"
          label={t('post.location.use')}
          busy={here.isPending}
          onPress={() => here.mutate()}
        />
      )}
      {hint ? <Txt variant="meta">{hint}</Txt> : null}
    </View>
  );
}

const styles = StyleSheet.create({ box: { gap: space.sm } });
