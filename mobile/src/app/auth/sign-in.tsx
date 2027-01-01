import { useLocalSearchParams } from 'expo-router';
import { useEffect, useEffectEvent, useState } from 'react';
import { BackHandler, StyleSheet, View } from 'react-native';
import { ApiError } from '@/api/client';
import { useConfig, useTeaser } from '@/api/queries';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { CodeField } from '@/components/CodeField';
import { DevCode } from '@/components/DevCode';
import { ErrorNote } from '@/components/ErrorNote';
import { Field } from '@/components/Field';
import { goBack, Screen } from '@/components/Screen';
import { Txt } from '@/components/Txt';
import { Wordmark } from '@/components/Wordmark';
import { useI18n } from '@/i18n';
import { GoogleButton, googleHere } from '@/lib/google';
import { useSignIn } from '@/lib/useSignIn';
import { useSecondsUntil } from '@/lib/useSecondsUntil';
import { isolate, looksLikeEmail } from '@/lib/validate';
import { useTheme } from '@/theme/ThemeProvider';
import { border, space } from '@/theme/tokens';

type Entry = ReturnType<typeof useSignIn>;
const TITLE = { address: 'auth.login', code: 'auth.code', names: 'auth.names' } as const;
const LENGTH = 6;

/** The only way in: an address and the code sent to it, or Google. New people say their name once. */
export default function SignInScreen() {
  const { t } = useI18n();
  const { next } = useLocalSearchParams<{ next?: string }>();
  const entry = useSignIn(next);
  const back = useEffectEvent(() => entry.back() || goBack());
  useEffect(() => {
    const listener = BackHandler.addEventListener('hardwareBackPress', () => {
      back();
      return true;
    });
    return () => listener.remove();
  }, []);
  return (
    <Screen title={t(TITLE[entry.step])} onBack={() => entry.back() || goBack()}>
      {entry.step === 'address' ? <Address entry={entry} next={next} /> : null}
      {entry.step === 'code' ? <Code entry={entry} /> : null}
      {entry.step === 'names' ? <NameFields entry={entry} /> : null}
    </Screen>
  );
}

function Address({ entry, next }: { entry: Entry; next: string | undefined }) {
  const { t } = useI18n();
  const { colors } = useTheme();
  const clientId = useConfig()?.sign_in?.google_client_id;
  const wanted = useTeaser(/^\/listing\/([\w-]+)$/.exec(next ?? '')?.[1] ?? '').data;
  const [checked, setChecked] = useState(false);
  const [googleFailed, setGoogleFailed] = useState(false);
  const { error } = entry;
  const codeFirst = error instanceof ApiError && error.details.reason === 'use_email';
  const submit = () => {
    setChecked(true);
    setGoogleFailed(false);
    if (looksLikeEmail(entry.email)) entry.sendCode();
  };
  return (
    <>
      <Wordmark height={64} />
      <Txt>{wanted ? t('auth.forOffer', { title: wanted.title }) : t('auth.needed')}</Txt>
      {codeFirst ? <Banner text={t('error.GOOGLE_REFUSED.use_email')} /> : <ErrorNote error={error} />}
      {googleFailed && !error ? <Banner kind="urgent" text={t('error.GOOGLE_UNREACHABLE')} /> : null}
      <Field
        label={t('auth.email')}
        hint={t('auth.emailHint')}
        value={entry.email}
        onChangeText={entry.setEmail}
        error={checked && !looksLikeEmail(entry.email) ? t('invalid.email') : undefined}
        inputMode="email"
        autoCapitalize="none"
        autoCorrect={false}
        autoComplete="email"
        textContentType="emailAddress"
        returnKeyType="send"
        onSubmitEditing={submit}
        maxLength={254}
      />
      <Button label={t('auth.sendCode')} busy={entry.sending} disabled={entry.busy} onPress={submit} />
      {clientId && googleHere ? (
        <GoogleButton
          clientId={clientId}
          above={
            <View style={styles.or}>
              <View style={[styles.line, { backgroundColor: colors.line }]} />
              <Txt color={colors.inkSoft}>{t('auth.or')}</Txt>
              <View style={[styles.line, { backgroundColor: colors.line }]} />
            </View>
          }
          onCredential={(credential) => {
            setGoogleFailed(false);
            entry.enterGoogle(credential);
          }}
          onProblem={() => setGoogleFailed(true)}
        />
      ) : null}
    </>
  );
}

function Code({ entry }: { entry: Entry }) {
  const { t, count } = useI18n();
  const { sent } = entry;
  const wait = useSecondsUntil(sent?.againAt ?? 0);
  return (
    <>
      {/* The answer decides this, not the build: a trial without a mail service says the code itself. */}
      {sent?.devCode ? (
        <DevCode code={sent.devCode} busy={entry.busy} onFill={entry.enterCode} />
      ) : (
        <Txt>{t('auth.codeSent', { email: isolate(entry.email) })}</Txt>
      )}
      <CodeField
        label={t('auth.code')}
        value={entry.code}
        length={LENGTH}
        onChange={entry.setCode}
        onComplete={entry.enterCode}
        disabled={entry.busy}
      />
      <ErrorNote error={entry.error} />
      <Button
        kind="secondary"
        label={wait > 0 ? count('auth.resendIn', wait) : t('auth.resend')}
        disabled={wait > 0 || entry.busy}
        busy={entry.sending}
        onPress={entry.sendCode}
      />
      <Button kind="quiet" label={t('auth.otherEmail')} onPress={() => entry.back()} />
    </>
  );
}

function NameFields({ entry }: { entry: Entry }) {
  const { t } = useI18n();
  const { names, setNames } = entry;
  const [checked, setChecked] = useState(false);
  const missing = (value: string) => (checked && !value.trim() ? t('invalid.name') : undefined);
  const submit = () => {
    setChecked(true);
    if (names.first_name.trim() && names.last_name.trim()) entry.enterNames();
  };
  return (
    <>
      <Txt>{t('auth.namesOnce')}</Txt>
      <Field
        autoFocus
        label={t('auth.firstName')}
        hint={t('auth.firstNameHint')}
        value={names.first_name}
        onChangeText={(first_name) => setNames((old) => ({ ...old, first_name }))}
        error={missing(names.first_name)}
        autoComplete="given-name"
        returnKeyType="next"
        maxLength={40}
      />
      <Field
        label={t('auth.lastName')}
        value={names.last_name}
        onChangeText={(last_name) => setNames((old) => ({ ...old, last_name }))}
        error={missing(names.last_name)}
        autoComplete="family-name"
        returnKeyType="go"
        onSubmitEditing={submit}
        maxLength={40}
      />
      <ErrorNote error={entry.error} />
      <Button label={t('auth.create')} busy={entry.busy} onPress={submit} />
    </>
  );
}

const styles = StyleSheet.create({
  or: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  line: { flex: 1, height: border.hairline },
});
