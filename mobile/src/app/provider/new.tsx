import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { queryClient } from '@/api/cache';
import { api } from '@/api/endpoints';
import { Screen } from '@/components/Screen';
import { ShopForm } from '@/components/ShopForm';
import { SignInFirst } from '@/components/SignInFirst';
import { useI18n } from '@/i18n';
import { fillFrom } from '@/lib/address';
import { emptyShop } from '@/lib/shopForm';
import { PlacePicker } from '@/map/PlacePicker';
import { usePickedPlace } from '@/state/pickedPlace';
import { useUser } from '@/state/session';

export default function NewShopScreen() {
  const { t } = useI18n();
  const user = useUser();
  if (user) return <NewShop />;
  return (
    <Screen flush title={t('shop.new')}>
      <SignInFirst title="shop.new" body="auth.needed" next="/provider/new" />
    </Screen>
  );
}

/** From the map to the shop: first where it stands, then its address and its name. */
function NewShop() {
  const { t } = useI18n();
  const from = useLocalSearchParams<{ lat?: string; lng?: string }>();
  const { at, around, set } = usePickedPlace();
  const [step, setStep] = useState<'map' | 'form'>('map');
  const [form, setForm] = useState(emptyShop);
  useEffect(() => () => set(null), [set]);
  const seen = { lat: Number(from.lat ?? NaN), lng: Number(from.lng ?? NaN) };
  if (step === 'map') {
    return (
      <PlacePicker
        title={t('shop.where')}
        start={at ?? (Number.isFinite(seen.lat + seen.lng) ? seen : null)}
        street={around?.street ?? null}
        onPicked={(point, found) => {
          set(point, found);
          setForm((old) => ({ ...old, address: fillFrom(old.address, found, around) }));
          setStep('form');
        }}
      />
    );
  }
  return (
    <ShopForm
      title={t('shop.new')}
      onBack={() => setStep('map')}
      form={form}
      setForm={setForm}
      save={api.createProvider}
      onSaved={(shop) => {
        queryClient.setQueryData(['provider', shop.id], shop);
        void queryClient.invalidateQueries({ queryKey: ['me'] });
        void queryClient.invalidateQueries({ queryKey: ['shops'] });
        router.replace({ pathname: '/provider/[id]', params: { id: shop.id, just: '1' } });
      }}
    />
  );
}
