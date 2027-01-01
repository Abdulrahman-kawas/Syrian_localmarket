import { useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { queryClient } from '@/api/cache';
import { api } from '@/api/endpoints';
import { useProvider } from '@/api/queries';
import type { Provider } from '@/api/types';
import { Loading } from '@/components/Loading';
import { goBack, Screen } from '@/components/Screen';
import { ShopForm } from '@/components/ShopForm';
import { useI18n } from '@/i18n';
import { shopFields } from '@/lib/shopForm';
import { GovernorateScope } from '@/theme/ThemeProvider';

export default function EditShopScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useI18n();
  const shop = useProvider(id);
  if (shop.data)
    return (
      <GovernorateScope code={shop.data.governorate}>
        <EditShop shop={shop.data} />
      </GovernorateScope>
    );
  return (
    <Screen flush title={t('shop.edit')}>
      <Loading error={shop.error} onRetry={() => void shop.refetch()} />
    </Screen>
  );
}

function EditShop({ shop }: { shop: Provider }) {
  const { t } = useI18n();
  const [form, setForm] = useState(() => shopFields(shop));
  return (
    <ShopForm
      title={t('shop.edit')}
      shop={shop}
      form={form}
      setForm={setForm}
      save={(input) => api.updateProvider(shop.id, input)}
      onSaved={(saved) => {
        queryClient.setQueryData(['provider', shop.id], saved);
        void queryClient.invalidateQueries({ queryKey: ['me'] });
        void queryClient.invalidateQueries({ queryKey: ['shops'] });
        goBack();
      }}
    />
  );
}
