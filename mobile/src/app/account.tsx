import { useMutation } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useState } from 'react';
import { api } from '@/api/endpoints';
import { putMe, useMe } from '@/api/queries';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { ErrorNote } from '@/components/ErrorNote';
import { Facts } from '@/components/Facts';
import { Field } from '@/components/Field';
import { Screen } from '@/components/Screen';
import { Ask } from '@/components/Sheet';
import { SignInFirst } from '@/components/SignInFirst';
import { useI18n } from '@/i18n';
import { phoneText } from '@/lib/validate';
import { useSession, useUser } from '@/state/session';
import type { Me } from '@/api/types';

export default function AccountScreen() {
  const { t } = useI18n();
  const stored = useUser();
  const me = useMe().data ?? stored;
  if (stored && me) return <Account me={me} />;
  return (
    <Screen flush title={t('me.account')}>
      <SignInFirst title="me.account" body="me.signedOut" next="/account" />
    </Screen>
  );
}

function Account({ me }: { me: Me }) {
  const { t, digits } = useI18n();
  const signOut = useSession((s) => s.signOut);
  const [first, setFirst] = useState(me.first_name);
  const [last, setLast] = useState(me.last_name);
  const [checked, setChecked] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const [password, setPassword] = useState('');
  const save = useMutation({
    mutationFn: () => api.updateMe({ first_name: first.trim(), last_name: last.trim() }),
    onSuccess: putMe,
  });
  const remove = useMutation({
    mutationFn: () => api.deleteMe(password),
    onSuccess: async () => {
      setLeaving(false);
      await signOut();
      router.dismissTo('/me');
    },
  });
  const changed = first.trim() !== me.first_name || last.trim() !== me.last_name;
  const missing = (value: string) => (checked && !value.trim() ? t('invalid.name') : undefined);
  return (
    <Screen title={t('me.account')}>
      <Field
        label={t('auth.firstName')}
        hint={t('auth.firstNameHint')}
        value={first}
        onChangeText={setFirst}
        error={missing(first)}
        maxLength={40}
      />
      <Field
        label={t('auth.lastName')}
        value={last}
        onChangeText={setLast}
        error={missing(last)}
        maxLength={40}
      />
      <Facts
        facts={[
          { label: t('auth.phone'), value: me.phone ? digits(phoneText(me.phone)) : t('me.none') },
          me.email !== null && { label: t('auth.email'), value: me.email },
        ]}
      />
      <ErrorNote error={save.error} />
      {save.isSuccess && !changed ? <Banner kind="ok" text={t('shop.saved')} /> : null}
      <Button
        label={t('action.save')}
        disabled={!changed}
        busy={save.isPending}
        onPress={() => {
          setChecked(true);
          if (first.trim() && last.trim()) save.mutate();
        }}
      />
      <Button kind="danger" label={t('me.delete')} onPress={() => setLeaving(true)} />
      <Ask
        danger
        open={leaving}
        title={t('me.delete')}
        body={t('me.delete.ask')}
        yes={t('me.delete')}
        busy={remove.isPending}
        disabled={password.length < 8}
        onYes={() => remove.mutate()}
        onClose={() => setLeaving(false)}
      >
        <Field
          secureTextEntry
          label={t('auth.password')}
          value={password}
          onChangeText={setPassword}
          autoCapitalize="none"
          autoComplete="current-password"
        />
        <ErrorNote error={remove.error} />
      </Ask>
    </Screen>
  );
}
