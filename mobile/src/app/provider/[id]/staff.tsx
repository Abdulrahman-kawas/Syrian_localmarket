import { useMutation, useQuery } from '@tanstack/react-query';
import { useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { queryClient } from '@/api/cache';
import { ApiError } from '@/api/client';
import { api } from '@/api/endpoints';
import { useProvider } from '@/api/queries';
import type { Member } from '@/api/types';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { ErrorNote } from '@/components/ErrorNote';
import { Field } from '@/components/Field';
import { Loading } from '@/components/Loading';
import { Screen } from '@/components/Screen';
import { Ask } from '@/components/Sheet';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { syrianPhone } from '@/lib/validate';
import { useTheme } from '@/theme/ThemeProvider';
import { border, space } from '@/theme/tokens';

/** Everyone hands over from their own account, so the record always names a person. */
export default function StaffScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const i18n = useI18n();
  const { t, date } = i18n;
  const { colors } = useTheme();
  const owner = useProvider(id).data?.my_role === 'owner';
  const key = ['members', id];
  const list = useQuery({ queryKey: key, queryFn: () => api.members(id) });
  const refresh = () => queryClient.invalidateQueries({ queryKey: key });
  const [phone, setPhone] = useState('');
  const [checked, setChecked] = useState(false);
  const [leaving, setLeaving] = useState<Member | null>(null);
  const add = useMutation({
    mutationFn: (number: string) => api.addMember(id, number),
    onSuccess: () => {
      setPhone('');
      setChecked(false);
      void refresh();
    },
  });
  const remove = useMutation({
    mutationFn: (member: Member) => api.removeMember(id, member.user_id),
    onSuccess: () => {
      setLeaving(null);
      void refresh();
    },
  });
  const unknown = add.error instanceof ApiError && add.error.status === 404;
  const number = syrianPhone(phone);

  return (
    <Screen title={t('shop.staff')}>
      <Txt>{t('shop.staffHint')}</Txt>
      {list.data?.map((member) => (
        <View key={member.user_id} style={[styles.person, { borderColor: colors.line }]}>
          <View style={styles.name}>
            <Txt variant="heading">{`${member.first_name} ${member.last_name}`}</Txt>
            <Txt variant="meta" color={colors.inkSoft}>
              {i18n.list([
                t(`shop.role.${member.role}`),
                t('shop.memberSince', { date: date(member.added_at.slice(0, 10)) }),
              ])}
            </Txt>
          </View>
          {owner && member.role !== 'owner' ? (
            <Button kind="danger" label={t('action.remove')} onPress={() => setLeaving(member)} />
          ) : null}
        </View>
      ))}
      {list.data ? null : <Loading error={list.error} onRetry={() => void list.refetch()} />}
      {owner ? (
        <>
          <Field
            label={t('shop.addStaff')}
            placeholder={t('auth.phoneHint')}
            value={phone}
            onChangeText={(value) => {
              setPhone(value);
              if (add.error) add.reset();
            }}
            error={checked && !number ? t('invalid.phone') : undefined}
            inputMode="tel"
          />
          {unknown ? <Banner kind="error" text={t('shop.staffNotFound')} /> : <ErrorNote error={add.error} />}
          <Button
            icon="plus"
            label={t('action.add')}
            busy={add.isPending}
            onPress={() => {
              setChecked(true);
              if (number) add.mutate(number);
            }}
          />
        </>
      ) : null}
      <Ask
        danger
        open={leaving !== null}
        title={t('action.remove')}
        body={t('shop.removeStaff.ask', { name: leaving?.first_name ?? '' })}
        yes={t('action.remove')}
        busy={remove.isPending}
        onYes={() => leaving && remove.mutate(leaving)}
        onClose={() => setLeaving(null)}
      >
        <ErrorNote error={remove.error} />
      </Ask>
    </Screen>
  );
}

const styles = StyleSheet.create({
  person: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.md,
    paddingBottom: space.md,
    borderBottomWidth: border.hairline,
  },
  name: { flex: 1 },
});
