import { useMutation, useQuery } from '@tanstack/react-query';
import { StyleSheet, View } from 'react-native';
import { queryClient } from '@/api/cache';
import { api } from '@/api/endpoints';
import { Button } from '@/components/Button';
import { ErrorNote } from '@/components/ErrorNote';
import { Loading } from '@/components/Loading';
import { Screen } from '@/components/Screen';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { useTheme } from '@/theme/ThemeProvider';
import { border, space } from '@/theme/tokens';

export default function BlocksScreen() {
  const { t } = useI18n();
  const { colors } = useTheme();
  const list = useQuery({ queryKey: ['blocks'], queryFn: api.blocks });
  const lift = useMutation({
    mutationFn: api.unblock,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['blocks'] });
      void queryClient.invalidateQueries({ queryKey: ['feed'] });
    },
  });
  return (
    <Screen title={t('me.blocks')}>
      <ErrorNote error={lift.error} />
      {list.data?.map((person) => (
        <View key={person.id} style={[styles.person, { borderColor: colors.line }]}>
          <Txt variant="heading" style={styles.name}>
            {person.first_name}
          </Txt>
          <Button
            kind="secondary"
            label={t('me.unblock')}
            busy={lift.isPending && lift.variables === person.id}
            onPress={() => lift.mutate(person.id)}
          />
        </View>
      ))}
      {list.data?.length === 0 ? <Txt>{t('me.blocksEmpty')}</Txt> : null}
      {list.data ? null : <Loading error={list.error} onRetry={() => void list.refetch()} />}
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
