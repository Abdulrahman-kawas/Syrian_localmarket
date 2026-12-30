import { useMutation } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import type { Image, Provider, ProviderInput, ProviderKind } from '@/api/types';
import { PROVIDER_KINDS } from '@/api/types';
import { useI18n } from '@/i18n';
import { localPhone, shopPhone } from '@/lib/validate';
import { usePickedPlace } from '@/state/pickedPlace';
import { Button } from './Button';
import { ErrorNote } from './ErrorNote';
import { Field } from './Field';
import { Group } from './Group';
import { OneOf, Toggle } from './Options';
import { PhotoPicker } from './PhotoPicker';
import { PlaceField } from './PlaceField';
import { Screen } from './Screen';

interface ShopFormProps {
  title: string;
  /** Absent for a new shop. */
  shop?: Provider;
  save: (input: ProviderInput) => Promise<Provider>;
  onSaved: (shop: Provider) => void;
}

const KINDS = PROVIDER_KINDS.filter((kind) => kind !== 'individual');

/** One form for opening a shop and for changing it. */
export function ShopForm({ title, shop, save, onSaved }: ShopFormProps) {
  const { t } = useI18n();
  const [name, setName] = useState(shop?.name ?? '');
  const [kind, setKind] = useState<ProviderKind | null>(shop?.kind ?? null);
  const [address, setAddress] = useState(shop?.address_note ?? '');
  const [phone, setPhone] = useState(shop?.phone ? localPhone(shop.phone) : '');
  const [open, setOpen] = useState(shop?.phone_public ?? true);
  const [photos, setPhotos] = useState<Image[]>(shop?.photo ? [shop.photo] : []);
  const [checked, setChecked] = useState(false);
  const { at, set } = usePickedPlace();
  const lat = shop?.location.lat;
  const lng = shop?.location.lng;
  useEffect(() => {
    set(lat !== undefined && lng !== undefined ? { lat, lng } : null);
    return () => set(null);
  }, [lat, lng, set]);

  const wrong = {
    name: name.trim().length >= 2 ? undefined : t('invalid.name'),
    kind: kind ? undefined : t('invalid.kind'),
    place: at ? undefined : t('invalid.location'),
    phone: !phone.trim() || shopPhone(phone) ? undefined : t('invalid.shopPhone'),
  };
  const send = useMutation({ mutationFn: save, onSuccess: onSaved });
  const submit = () => {
    setChecked(true);
    if (Object.values(wrong).some(Boolean) || !kind || !at) return;
    send.mutate({
      name: name.trim(),
      kind,
      lat: at.lat,
      lng: at.lng,
      address_note: address.trim() || null,
      phone: shopPhone(phone),
      phone_public: open,
      photo_media_id: photos[0]?.id ?? null,
    });
  };
  const shown = (field: keyof typeof wrong) => (checked ? wrong[field] : undefined);

  return (
    <Screen
      title={title}
      dock={
        <>
          <ErrorNote error={send.error} />
          <Button icon="check" label={t('action.save')} busy={send.isPending} onPress={submit} />
        </>
      }
    >
      <Field
        label={t('shop.name')}
        value={name}
        onChangeText={setName}
        error={shown('name')}
        maxLength={80}
      />
      <Group title={t('shop.kind')} error={shown('kind')}>
        <OneOf
          label={t('shop.kind')}
          value={kind}
          onChange={setKind}
          options={KINDS.map((value) => ({ value, label: t(`kind.${value}`) }))}
        />
      </Group>
      <PlaceField error={shown('place')} />
      <Field
        label={t('common.optional', { label: t('post.address') })}
        placeholder={t('post.addressHint')}
        value={address}
        onChangeText={setAddress}
        maxLength={200}
      />
      <Field
        label={t('common.optional', { label: t('shop.phone') })}
        value={phone}
        onChangeText={setPhone}
        error={shown('phone')}
        inputMode="tel"
      />
      {phone.trim() ? <Toggle label={t('shop.phonePublic')} value={open} onChange={setOpen} /> : null}
      <Group title={t('common.optional', { label: t('post.photo') })}>
        <PhotoPicker photos={photos} max={1} onChange={setPhotos} />
      </Group>
    </Screen>
  );
}
