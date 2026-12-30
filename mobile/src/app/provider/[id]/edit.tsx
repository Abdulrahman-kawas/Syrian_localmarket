import { useLocalSearchParams } from 'expo-router';
import { queryClient } from '@/api/cache';
import { api } from '@/api/endpoints';
import { useProvider } from '@/api/queries';
import { Loading } from '@/components/Loading';
import { goBack, Screen } from '@/components/Screen';
import { ShopForm } from '@/components/ShopForm';
import { useI18n } from '@/i18n';

export default function EditShopScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useI18n();
  const shop = useProvider(id);
  if (!shop.data) {
    return (
      <Screen title={t('shop.edit')}>
        <Loading error={shop.error} onRetry={() => void shop.refetch()} />
      </Screen>
    );
  }
  return (
    <ShopForm
      title={t('shop.edit')}
      shop={shop.data}
      save={(input) => api.updateProvider(id, input)}
      onSaved={(saved) => {
        queryClient.setQueryData(['provider', id], saved);
        void queryClient.invalidateQueries({ queryKey: ['me'] });
        goBack();
      }}
    />
  );
}
