import * as Location from 'expo-location';
import { Linking, Platform } from 'react-native';
import { useI18n } from '@/i18n';
import { Banner } from './Banner';

interface LocationProblemProps {
  denied: boolean;
  kind?: 'urgent' | 'error';
}

/** Why the phone's place is unknown. Once the phone no longer asks, its settings are the only way left. */
export function LocationProblem({ denied, kind = 'urgent' }: LocationProblemProps) {
  const { t } = useI18n();
  const [permission] = Location.useForegroundPermissions();
  const settled = denied && permission?.canAskAgain === false && Platform.OS !== 'web';
  return (
    <Banner
      kind={kind}
      text={t(denied ? 'location.denied' : 'location.failed')}
      action={
        settled
          ? { label: t('action.settings'), onPress: () => void Linking.openSettings().catch(() => {}) }
          : undefined
      }
    />
  );
}
