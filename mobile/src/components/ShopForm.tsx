import { useMutation } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useEffect, useState, type Dispatch, type SetStateAction } from 'react';
import { PROVIDER_KINDS, type Provider, type ProviderInput } from '@/api/types';
import { useI18n } from '@/i18n';
import { sameName } from '@/lib/address';
import { checkShop, farMove, toProvider, type ShopFields, type ShopProblems } from '@/lib/shopForm';
import { usePlace } from '@/lib/usePlace';
import { useUser } from '@/state/session';
import { AddressFields } from './AddressFields';
import { Banner } from './Banner';
import { Button } from './Button';
import { ErrorNote } from './ErrorNote';
import { Field } from './Field';
import { Group } from './Group';
import { OneOf, Toggle } from './Options';
import { PhotoPicker } from './PhotoPicker';
import { PlaceField } from './PlaceField';
import { Screen } from './Screen';
import { Sheet } from './Sheet';
import { Txt } from './Txt';

interface ShopFormProps {
  title: string;
  onBack?: () => void;
  /** Absent for a new shop. */
  shop?: Provider;
  form: ShopFields;
  setForm: Dispatch<SetStateAction<ShopFields>>;
  save: (input: ProviderInput) => Promise<Provider>;
  onSaved: (shop: Provider) => void;
}

const KINDS = PROVIDER_KINDS.filter((kind) => kind !== 'individual');

/** One form for putting a shop on the map and for changing it. */
export function ShopForm({ title, onBack, shop, form, setForm, save, onSaved }: ShopFormProps) {
  const { t, distance } = useI18n();
  const mine = useUser()?.providers ?? [];
  const change = (patch: Partial<ShopFields>) => setForm((old) => ({ ...old, ...patch }));
  const place = usePlace((fill) => setForm((old) => ({ ...old, address: fill(old.address) })));
  const { at, set } = place;
  const lat = shop?.location.lat;
  const lng = shop?.location.lng;
  useEffect(() => {
    if (lat === undefined || lng === undefined) return;
    set({ lat, lng });
    return () => set(null);
  }, [lat, lng, set]);

  const [checked, setChecked] = useState(false);
  const problems = checkShop(form, at, shop === undefined);
  const wrong = (field: keyof ShopProblems) => {
    const key = checked ? problems[field] : undefined;
    return key && t(key);
  };
  const send = useMutation({ mutationFn: save, onSuccess: onSaved });
  const post = () => {
    if (form.kind && at) send.mutate(toProvider(form, form.kind, at));
  };
  // A second shop of the same name at the same door is most often the first one again.
  const twin = shop ? undefined : place.near.find(({ name }) => sameName(name, form.name));
  const [asking, setAsking] = useState(false);
  const submit = () => {
    setChecked(true);
    if (Object.keys(problems).length > 0) return;
    if (twin) setAsking(true);
    else post();
  };
  const far = shop ? farMove(shop, at) : null;
  const firstProblem = checked ? Object.values(problems)[0] : undefined;

  const where = (
    <>
      <PlaceField error={wrong('place')} />
      {far !== null ? <Banner text={t('shop.move.note', { value: distance(far) })} /> : null}
      <AddressFields
        door
        value={form.address}
        onChange={(address) => change({ address })}
        streets={place.streets}
        error={wrong('address')}
      />
    </>
  );
  const who = (
    <>
      <Field
        label={t('shop.name')}
        value={form.name}
        onChangeText={(name) => change({ name })}
        error={wrong('name')}
        maxLength={80}
      />
      <Group title={t('shop.kind')} error={wrong('kind')}>
        <OneOf
          label={t('shop.kind')}
          value={form.kind}
          onChange={(kind) => change({ kind })}
          options={KINDS.map((value) => ({ value, label: t(`kind.${value}`) }))}
        />
      </Group>
    </>
  );
  return (
    <Screen
      title={title}
      onBack={onBack}
      dock={
        <>
          {firstProblem ? <Banner kind="error" text={t(firstProblem)} /> : <ErrorNote error={send.error} />}
          <Button
            icon={shop ? 'check' : 'pin'}
            label={t(shop ? 'action.save' : 'shop.put')}
            busy={send.isPending}
            onPress={submit}
          />
        </>
      }
    >
      {shop ? who : where}
      {shop ? where : who}
      <Field
        label={t('common.optional', { label: t('shop.phone') })}
        value={form.phone}
        onChangeText={(phone) => change({ phone })}
        error={wrong('phone')}
        inputMode="tel"
      />
      {form.phone.trim() ? (
        <Toggle
          label={t('shop.phonePublic')}
          value={form.phonePublic}
          onChange={(phonePublic) => change({ phonePublic })}
        />
      ) : null}
      <Group title={t('common.optional', { label: t('post.photo') })}>
        <PhotoPicker photos={form.photos} max={1} onChange={(photos) => change({ photos })} />
      </Group>
      {twin ? (
        <Sheet open={asking} title={t('shop.twin.title')} onClose={() => setAsking(false)}>
          <Txt>{t('shop.twin.body', { name: twin.name, value: distance(twin.distance_m) })}</Txt>
          <Button
            label={t('shop.twin.mine')}
            onPress={() => {
              setAsking(false);
              if (mine.some(({ id }) => id === twin.id))
                router.replace({ pathname: '/provider/[id]/verify', params: { id: twin.id } });
              else router.replace({ pathname: '/provider/[id]', params: { id: twin.id, mine: '1' } });
            }}
          />
          <Button
            kind="secondary"
            label={t('shop.twin.other')}
            onPress={() => {
              setAsking(false);
              post();
            }}
          />
        </Sheet>
      ) : null}
    </Screen>
  );
}
