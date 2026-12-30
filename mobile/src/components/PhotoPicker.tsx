import { useMutation } from '@tanstack/react-query';
import { Image } from 'expo-image';
import { StyleSheet, View } from 'react-native';
import { ApiError } from '@/api/client';
import type { Image as ApiImage } from '@/api/types';
import { useI18n } from '@/i18n';
import { takePhoto } from '@/lib/photo';
import { useTheme } from '@/theme/ThemeProvider';
import { radius, size, space } from '@/theme/tokens';
import { Banner } from './Banner';
import { Button } from './Button';
import { ErrorNote } from './ErrorNote';
import { Icon } from './Icon';
import { Press } from './Press';

interface PhotoPickerProps {
  photos: ApiImage[];
  max: number;
  onChange: (photos: ApiImage[]) => void;
}

export function PhotoPicker({ photos, max, onChange }: PhotoPickerProps) {
  const { t } = useI18n();
  const { colors } = useTheme();
  const add = useMutation({
    mutationFn: takePhoto,
    onSuccess: (photo) => photo && onChange([...photos, photo]),
  });
  return (
    <View style={styles.box}>
      {photos.length > 0 ? (
        <View style={styles.photos}>
          {photos.map((photo) => (
            <View key={photo.id} style={{ backgroundColor: photo.color }}>
              <Image source={{ uri: photo.w240 }} style={styles.photo} contentFit="cover" />
              <Press
                aria-label={t('action.remove')}
                onPress={() => onChange(photos.filter((other) => other.id !== photo.id))}
                style={[styles.remove, { backgroundColor: colors.raised }]}
                pressedStyle={{ backgroundColor: colors.pressed }}
              >
                <Icon name="close" size={20} />
              </Press>
            </View>
          ))}
        </View>
      ) : null}
      {add.error instanceof ApiError ? (
        <ErrorNote error={add.error} />
      ) : add.error ? (
        <Banner kind="error" text={t('post.photoFailed')} />
      ) : null}
      {photos.length < max ? (
        <View style={styles.pair}>
          {(['camera', 'library'] as const).map((source) => (
            <View key={source} style={styles.half}>
              <Button
                kind="secondary"
                icon={source === 'camera' ? 'camera' : 'plus'}
                label={t(source === 'camera' ? 'post.takePhoto' : 'post.pickPhoto')}
                busy={add.isPending && add.variables === source}
                disabled={add.isPending}
                onPress={() => add.mutate(source)}
              />
            </View>
          ))}
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  box: { gap: space.sm },
  photos: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  photo: { width: 100, height: 100, borderRadius: radius.photo },
  remove: {
    position: 'absolute',
    top: 0,
    end: 0,
    width: size.touch,
    height: size.touch,
    alignItems: 'center',
    justifyContent: 'center',
  },
  pair: { flexDirection: 'row', gap: space.sm },
  half: { flex: 1, minWidth: 0 },
});
