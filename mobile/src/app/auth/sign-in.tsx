import { useMutation } from '@tanstack/react-query';
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { ApiError } from '@/api/client';
import { api } from '@/api/endpoints';
import { useConfig } from '@/api/queries';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { ErrorNote } from '@/components/ErrorNote';
import { Field } from '@/components/Field';
import { Toggle } from '@/components/Options';
import { Screen } from '@/components/Screen';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { toLatinDigits } from '@/i18n/format';
import { finishSignIn } from '@/lib/requireAccount';
import { useSession } from '@/state/session';
import { useTheme } from '@/theme/ThemeProvider';

export default function SignInScreen() {
  const { t, language } = useI18n();
  const { colors } = useTheme();
  const { next, done } = useLocalSearchParams<{ next?: string; done?: string }>();
  const app = useConfig()?.app;
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [visible, setVisible] = useState(false);
  const signIn = useSession((s) => s.signIn);

  const login = useMutation({
    mutationFn: () => api.login(toLatinDigits(identifier.trim()), password),
    onSuccess: (tokens) => {
      signIn(tokens);
      finishSignIn(next);
    },
    onError: (error) => {
      if (!(error instanceof ApiError) || error.code !== 'NOT_VERIFIED') return;
      const { user_id, channel } = error.details as { user_id: string; channel: string };
      router.push({ pathname: '/auth/verify', params: { user_id, channel, next } });
    },
  });
  const ready = identifier.trim().length > 3 && password.length > 0;
  const submit = () => ready && login.mutate();

  return (
    <Screen title={t('auth.login')}>
      {done ? <Banner kind="ok" text={t('auth.resetDone')} /> : null}
      <Txt color={colors.inkSoft}>
        {next
          ? t('auth.needed')
          : app
            ? t('auth.welcome', { app: language === 'ar' ? app.name_ar : app.name_en })
            : ''}
      </Txt>
      <Field
        label={t('auth.identifier')}
        value={identifier}
        onChangeText={setIdentifier}
        autoCapitalize="none"
        autoCorrect={false}
        autoComplete="username"
        inputMode="email"
        returnKeyType="next"
      />
      <Field
        label={t('auth.password')}
        value={password}
        onChangeText={setPassword}
        secureTextEntry={!visible}
        autoCapitalize="none"
        autoComplete="current-password"
        returnKeyType="go"
        onSubmitEditing={submit}
      />
      <Toggle label={t('auth.showPassword')} value={visible} onChange={setVisible} />
      <ErrorNote error={login.error} />
      <Button label={t('auth.login')} onPress={submit} disabled={!ready} busy={login.isPending} />
      <Button
        kind="secondary"
        label={t('auth.signup')}
        onPress={() => router.push({ pathname: '/auth/sign-up', params: { next } })}
      />
      <Button
        kind="quiet"
        label={t('auth.forgot')}
        onPress={() => router.push({ pathname: '/auth/forgot', params: { identifier } })}
      />
    </Screen>
  );
}
