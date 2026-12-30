import { router } from 'expo-router';
import { StyleSheet, View } from 'react-native';
import type { Provider } from '@/api/types';
import { useI18n } from '@/i18n';
import { serverNow } from '@/lib/clock';
import { standingOf } from '@/lib/standing';
import { space } from '@/theme/tokens';
import { Banner } from './Banner';
import { Button } from './Button';
import { Txt } from './Txt';

/** For the people who work in a shop: whether it was checked, how long it may go on without, and what to do. */
export function ShopStanding({ shop }: { shop: Provider }) {
  const { t, count } = useI18n();
  const standing = standingOf(shop, serverNow());
  // Checked, and moved since: the place is looked at once more, the mark stays.
  if (standing.state === 'verified')
    return shop.verify_pending ? <Banner text={t('shop.move.pending')} /> : null;
  if (standing.state === 'pending') return <Banner text={t('verify.pending')} />;
  const ask = (
    <Button
      kind={standing.state === 'stopped' ? 'primary' : 'secondary'}
      icon="shield"
      label={t('verify.ask')}
      onPress={() => router.push({ pathname: '/provider/[id]/verify', params: { id: shop.id } })}
    />
  );
  return (
    <View style={styles.box}>
      {standing.state === 'stopped' ? (
        <>
          <Banner kind="urgent" text={t('verify.stopped.title')} />
          <Txt>{t('verify.stopped.body')}</Txt>
        </>
      ) : (
        <Banner
          text={standing.daysLeft === null ? t('verify.open') : count('verify.daysLeft', standing.daysLeft)}
        />
      )}
      {shop.my_role === 'owner' ? ask : <Txt>{t('verify.staff')}</Txt>}
    </View>
  );
}

const styles = StyleSheet.create({ box: { gap: space.md } });
