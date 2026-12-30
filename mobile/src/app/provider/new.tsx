import { router } from 'expo-router';
import { queryClient } from '@/api/cache';
import { api } from '@/api/endpoints';
import { Screen } from '@/components/Screen';
import { ShopForm } from '@/components/ShopForm';
import { SignInFirst } from '@/components/SignInFirst';
import { useI18n } from '@/i18n';
import { useUser } from '@/state/session';

export default function NewShopScreen() {
  const { t } = useI18n();
  const user = useUser();
  if (!user) {
    return (
      <Screen flush title={t('shop.new')}>
        <SignInFirst title="shop.new" body="auth.needed" next="/provider/new" />
      </Screen>
    );
  }
  return (
    <ShopForm
      title={t('shop.new')}
      save={api.createProvider}
      onSaved={(shop) => {
        queryClient.setQueryData(['provider', shop.id], shop);
        void queryClient.invalidateQueries({ queryKey: ['me'] });
        router.replace({ pathname: '/provider/[id]', params: { id: shop.id } });
      }}
    />
  );
}
