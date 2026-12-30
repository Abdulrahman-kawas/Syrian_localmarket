import { useMutation } from '@tanstack/react-query';
import * as Location from 'expo-location';
import { router } from 'expo-router';
import { StyleSheet, View } from 'react-native';
import { useI18n } from '@/i18n';
import { usePickedPlace } from '@/state/pickedPlace';
import { readPosition } from '@/state/position';
import { space } from '@/theme/tokens';
import { Banner } from './Banner';
import { Button } from './Button';
import { Txt } from './Txt';

/** Where the food will be handed over: here and now, or a point on the map. */
export function PlaceField({ hint, error }: { hint?: string; error?: string }) {
  const { t } = useI18n();
  const { at, set } = usePickedPlace();
  const here = useMutation({
    mutationFn: async () => {
      const permission = await Location.requestForegroundPermissionsAsync();
      if (!permission.granted) throw new Error('denied');
      set((await readPosition()).at);
    },
  });
  return (
    <View style={styles.box}>
      <Txt variant="bodyBold">{t('post.location')}</Txt>
      {at ? <Banner kind="ok" icon="pin" text={t('post.location.set')} /> : null}
      {here.error ? (
        <Banner
          kind="error"
          text={t(here.error.message === 'denied' ? 'location.denied' : 'location.failed')}
        />
      ) : error && !at ? (
        <Banner kind="error" text={error} />
      ) : null}
      <Button
        kind="secondary"
        icon="locate"
        label={t('post.location.use')}
        busy={here.isPending}
        onPress={() => here.mutate()}
      />
      <Button
        kind="secondary"
        icon="map"
        label={t('post.location.map')}
        onPress={() => router.push('/pick-place')}
      />
      {hint ? <Txt variant="meta">{hint}</Txt> : null}
    </View>
  );
}

const styles = StyleSheet.create({ box: { gap: space.sm } });
