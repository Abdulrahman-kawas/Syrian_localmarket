import { StyleSheet, View } from 'react-native';
import type { StreetNear } from '@/api/types';
import { useI18n } from '@/i18n';
import { holdsNumber, LONGEST, type AddressForm, type AddressPart } from '@/lib/address';
import { space } from '@/theme/tokens';
import { Field } from './Field';
import { FieldNote } from './FieldNote';
import { OneOf } from './Options';

interface AddressFieldsProps {
  value: AddressForm;
  onChange: (value: AddressForm) => void;
  /** Known around the pin: pressed instead of typed. */
  streets: readonly StreetNear[];
  /** Building and floor. Left out where the food is handed over in the street. */
  door: boolean;
  hint?: string;
  error?: string;
}

/** An address in parts, in the order in which one looks for it. */
export function AddressFields({ value, onChange, streets, door, hint, error }: AddressFieldsProps) {
  const { t, language } = useI18n();
  // Said where it is wrong. What is missing altogether is asked for at the street.
  const numbers = Object.values(value).some(holdsNumber);
  const part = (key: AddressPart) => ({
    error: (numbers ? holdsNumber(value[key]) : key === 'street') ? error : undefined,
    value: value[key],
    onChangeText: (text: string) => onChange({ ...value, [key]: text }),
    maxLength: LONGEST[key],
    autoCorrect: false,
  });
  return (
    <View style={styles.box}>
      <Field label={t('address.street')} {...part('street')} />
      {streets.length > 0 ? (
        <OneOf
          label={t('pick.streets')}
          value={value.street}
          onChange={(street) => onChange({ ...value, street })}
          options={streets.map((item) => ({
            value: item.name_ar,
            label: (language === 'en' && item.name_en) || item.name_ar,
          }))}
        />
      ) : null}
      {door ? (
        <View style={styles.pair}>
          <View style={styles.half}>
            <Field label={t('address.building')} {...part('building')} />
          </View>
          <View style={styles.half}>
            <Field label={t('address.floor')} {...part('floor')} />
          </View>
        </View>
      ) : null}
      <Field label={t('address.landmark')} placeholder={t('post.addressHint')} {...part('landmark')} />
      <Field label={t('address.quarter')} {...part('quarter')} />
      {hint ? <FieldNote hint={hint} /> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  box: { gap: space.md },
  pair: { flexDirection: 'row', gap: space.md },
  half: { flex: 1, minWidth: 0 },
});
