import { useMutation } from '@tanstack/react-query';
import { useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { api } from '@/api/endpoints';
import type { CodeSent } from '@/api/types';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { CodeEntry } from '@/components/CodeEntry';
import { ErrorNote } from '@/components/ErrorNote';
import { Screen } from '@/components/Screen';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { finishSignIn } from '@/lib/requireAccount';
import { useSession } from '@/state/session';
import { space } from '@/theme/tokens';

const LENGTH = 6;
const WAIT_SECONDS = 60;

export default function VerifyScreen() {
  const { t, count, digits } = useI18n();
  const params = useLocalSearchParams<{
    user_id: string;
    channel?: string;
    dev_code?: string;
    next?: string;
  }>();
  const signIn = useSession((s) => s.signIn);
  const [code, setCode] = useState('');
  const [devCode, setDevCode] = useState(params.dev_code);
  const [wait, setWait] = useState(WAIT_SECONDS);

  useEffect(() => {
    const timer = setInterval(() => setWait((left) => Math.max(0, left - 1)), 1000);
    return () => clearInterval(timer);
  }, []);

  const verify = useMutation({
    mutationFn: (typed: string) => api.verify(params.user_id, typed),
    onSuccess: (tokens) => {
      signIn(tokens);
      finishSignIn(params.next);
    },
    onError: () => setCode(''),
  });
  const resend = useMutation({
    mutationFn: () => api.resend(params.user_id),
    onSuccess: (sent: CodeSent) => {
      setWait(sent.resend_after);
      setDevCode(sent.dev_code ?? undefined);
    },
  });

  return (
    <Screen title={t('auth.code')} flush>
      <View style={styles.words}>
        <Txt>{t(params.channel === 'email' ? 'auth.codeSent.email' : 'auth.codeSent.whatsapp')}</Txt>
        {devCode ? <Banner text={t('auth.devCode', { code: digits(devCode) })} /> : null}
        <ErrorNote error={verify.error ?? resend.error} />
      </View>
      <CodeEntry
        value={code}
        length={LENGTH}
        onChange={setCode}
        onComplete={(typed) => verify.mutate(typed)}
        disabled={verify.isPending}
      />
      <View style={styles.words}>
        <Button
          kind="secondary"
          label={wait > 0 ? count('auth.resendIn', wait) : t('auth.resend')}
          disabled={wait > 0}
          busy={resend.isPending}
          onPress={() => resend.mutate()}
        />
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({ words: { padding: space.gutter, gap: space.md } });
