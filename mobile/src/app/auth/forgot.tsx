import { useMutation } from '@tanstack/react-query';
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { api } from '@/api/endpoints';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { ErrorNote } from '@/components/ErrorNote';
import { Field } from '@/components/Field';
import { Toggle } from '@/components/Options';
import { Screen } from '@/components/Screen';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { toLatinDigits } from '@/i18n/format';

export default function ForgotScreen() {
  const { t, digits } = useI18n();
  const params = useLocalSearchParams<{ identifier?: string }>();
  const [identifier, setIdentifier] = useState(params.identifier ?? '');
  const [code, setCode] = useState('');
  const [password, setPassword] = useState('');
  const [visible, setVisible] = useState(false);
  const who = toLatinDigits(identifier.trim());

  const ask = useMutation({ mutationFn: () => api.forgot(who) });
  const reset = useMutation({
    mutationFn: () => api.reset(who, code, password),
    onSuccess: () => router.dismissTo({ pathname: '/auth/sign-in', params: { done: '1' } }),
  });

  return (
    <Screen title={t('auth.forgot')}>
      <Field
        label={t('auth.identifier')}
        value={identifier}
        onChangeText={setIdentifier}
        editable={!ask.data}
        autoCapitalize="none"
        autoCorrect={false}
        inputMode="email"
      />
      {ask.data ? (
        <>
          <Txt>{t('auth.forgotBody')}</Txt>
          {ask.data.dev_code ? (
            <Banner text={t('auth.devCode', { code: digits(ask.data.dev_code) })} />
          ) : null}
          <Field
            numeric
            label={t('auth.code')}
            value={code}
            onChangeText={setCode}
            maxLength={6}
            autoComplete="one-time-code"
          />
          <Field
            label={t('auth.newPassword')}
            hint={t('auth.passwordHint')}
            value={password}
            onChangeText={setPassword}
            secureTextEntry={!visible}
            autoCapitalize="none"
            autoComplete="new-password"
          />
          <Toggle label={t('auth.showPassword')} value={visible} onChange={setVisible} />
          <ErrorNote error={reset.error} />
          <Button
            label={t('auth.reset')}
            disabled={code.length !== 6 || password.length < 8}
            busy={reset.isPending}
            onPress={() => reset.mutate()}
          />
        </>
      ) : (
        <>
          <ErrorNote error={ask.error} />
          <Button
            label={t('action.continue')}
            disabled={who.length < 4}
            busy={ask.isPending}
            onPress={() => ask.mutate()}
          />
        </>
      )}
    </Screen>
  );
}
