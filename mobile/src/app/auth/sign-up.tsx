import { useMutation } from '@tanstack/react-query';
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { ApiError } from '@/api/client';
import { api } from '@/api/endpoints';
import { useConfig } from '@/api/queries';
import type { Channel } from '@/api/types';
import { Button } from '@/components/Button';
import { Segmented } from '@/components/Choice';
import { ErrorNote } from '@/components/ErrorNote';
import { Field } from '@/components/Field';
import { Toggle } from '@/components/Options';
import { Screen } from '@/components/Screen';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { looksLikeEmail, syrianPhone } from '@/lib/validate';

export default function SignUpScreen() {
  const { t, language } = useI18n();
  const { next } = useLocalSearchParams<{ next?: string }>();
  const features = useConfig()?.features;
  const [first, setFirst] = useState('');
  const [last, setLast] = useState('');
  const [phone, setPhone] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [visible, setVisible] = useState(false);
  const [chosen, setChannel] = useState<Channel>('whatsapp');
  const [checked, setChecked] = useState(false);
  // Offer only what the server can deliver; with neither, a development server shows the code itself.
  const both = features ? features.whatsapp === features.email : true;
  const channel: Channel = both ? chosen : features?.email ? 'email' : 'whatsapp';

  const wrong = {
    first: first.trim() ? undefined : t('invalid.name'),
    last: last.trim() ? undefined : t('invalid.name'),
    phone: syrianPhone(phone) ? undefined : t('invalid.phone'),
    email: looksLikeEmail(email) || (!email.trim() && channel !== 'email') ? undefined : t('invalid.email'),
    password: password.length >= 8 ? undefined : t('invalid.password'),
  };

  const signup = useMutation({
    mutationFn: () =>
      api.signup({
        first_name: first.trim(),
        last_name: last.trim(),
        phone: syrianPhone(phone) ?? '',
        email: email.trim() || undefined,
        password,
        locale: language,
        channel,
      }),
    onSuccess: (sent) =>
      router.push({
        pathname: '/auth/verify',
        params: { user_id: sent.user_id, channel: sent.channel, dev_code: sent.dev_code ?? undefined, next },
      }),
  });
  const taken = signup.error instanceof ApiError ? signup.error.code : null;
  const submit = () => {
    setChecked(true);
    if (!Object.values(wrong).some(Boolean)) signup.mutate();
  };
  const shown = (field: keyof typeof wrong) => (checked ? wrong[field] : undefined);

  return (
    <Screen title={t('auth.signup')}>
      <Txt>{t('auth.needed')}</Txt>
      <Field
        label={t('auth.firstName')}
        hint={t('auth.firstNameHint')}
        value={first}
        onChangeText={setFirst}
        error={shown('first')}
        autoComplete="given-name"
        maxLength={40}
      />
      <Field
        label={t('auth.lastName')}
        value={last}
        onChangeText={setLast}
        error={shown('last')}
        autoComplete="family-name"
        maxLength={40}
      />
      <Field
        label={t('auth.phone')}
        value={phone}
        onChangeText={setPhone}
        placeholder={t('auth.phoneHint')}
        error={shown('phone')}
        inputMode="tel"
        autoComplete="tel"
      />
      {both ? (
        <Segmented
          label={t('auth.channel')}
          value={channel}
          onChange={setChannel}
          options={[
            { value: 'whatsapp', label: t('auth.channel.whatsapp') },
            { value: 'email', label: t('auth.channel.email') },
          ]}
        />
      ) : null}
      <Field
        label={channel === 'email' ? t('auth.email') : t('common.optional', { label: t('auth.email') })}
        value={email}
        onChangeText={setEmail}
        error={shown('email')}
        inputMode="email"
        autoCapitalize="none"
        autoCorrect={false}
        autoComplete="email"
      />
      <Field
        label={t('auth.password')}
        hint={t('auth.passwordHint')}
        value={password}
        onChangeText={setPassword}
        error={shown('password')}
        secureTextEntry={!visible}
        autoCapitalize="none"
        autoComplete="new-password"
      />
      <Toggle label={t('auth.showPassword')} value={visible} onChange={setVisible} />
      <ErrorNote error={signup.error} />
      <Button label={t('auth.create')} onPress={submit} busy={signup.isPending} />
      {taken === 'PHONE_TAKEN' || taken === 'EMAIL_TAKEN' ? (
        <Button kind="secondary" label={t('auth.haveAccount')} onPress={() => router.back()} />
      ) : null}
    </Screen>
  );
}
