import { goBack } from '@/components/Screen';
import { useI18n } from '@/i18n';
import { PlacePicker } from '@/map/PlacePicker';
import { usePickedPlace } from '@/state/pickedPlace';

/** The place of an offer or a shop that is being filled in. */
export default function PickPlaceScreen() {
  const { t } = useI18n();
  const { at, around, set } = usePickedPlace();
  return (
    <PlacePicker
      title={t('post.location')}
      start={at}
      street={around?.street ?? null}
      onPicked={(point, found) => {
        set(point, found);
        goBack();
      }}
    />
  );
}
