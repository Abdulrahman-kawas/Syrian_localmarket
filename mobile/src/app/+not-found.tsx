import { router } from 'expo-router';
import { Empty } from '@/components/Empty';
import { Screen } from '@/components/Screen';
import { useI18n } from '@/i18n';

/** A link that leads nowhere. */
export default function NotFound() {
  const { t } = useI18n();
  return (
    <Screen title={t('nav.nowhere.title')} flush>
      <Empty
        title={t('nav.nowhere.title')}
        body={t('nav.nowhere.body')}
        action={{ label: t('tab.near'), onPress: () => router.replace('/') }}
      />
    </Screen>
  );
}
