import { Image } from 'expo-image';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { CATEGORIES } from '@/api/types';
import { Button } from '@/components/Button';
import { Chips, Segmented } from '@/components/Choice';
import { CodeEntry } from '@/components/CodeEntry';
import { Empty } from '@/components/Empty';
import { Field } from '@/components/Field';
import { foodImages } from '@/components/foodImages';
import { GovernorateRow } from '@/components/GovernorateRow';
import { Icon } from '@/components/Icon';
import { icons, type IconName } from '@/components/icons';
import { Meeting } from '@/components/Meeting';
import { LiveNumber, NumberTiles } from '@/components/NumberTiles';
import { OfferRow } from '@/components/OfferRow';
import { Screen } from '@/components/Screen';
import { SectionTitle } from '@/components/SectionTitle';
import { Stepper } from '@/components/Stepper';
import { Txt } from '@/components/Txt';
import { GALLERY_NOW, galleryCodes, galleryOffers } from '@/fixtures';
import { useI18n } from '@/i18n';
import { usePreferences } from '@/state/preferences';
import { governorates } from '@/theme/governorates';
import { parts } from '@/looks/parts';
import { space } from '@/theme/tokens';

const noop = () => {};

/** Every part of the design in one place, for the team. Only in development builds. */
export default function GalleryScreen() {
  const { t, count, language, price } = useI18n();
  const { themeMode, digits, governorate, update } = usePreferences();
  const [filter, setFilter] = useState<'all' | 'free'>('all');
  const [amount, setAmount] = useState('80');
  const [quantity, setQuantity] = useState(2);
  const [code, setCode] = useState('7391');
  const [locked, setLocked] = useState(true);
  return (
    <Screen flush title="أبلق">
      <View style={styles.block}>
        <Segmented
          label={t('settings.language')}
          value={language}
          onChange={(value) => update({ language: value })}
          options={[
            { value: 'ar', label: t('language.ar') },
            { value: 'en', label: t('language.en') },
          ]}
        />
        <Segmented
          label={t('settings.theme')}
          value={themeMode}
          onChange={(value) => update({ themeMode: value })}
          options={[
            { value: 'light', label: t('settings.theme.light') },
            { value: 'dark', label: t('settings.theme.dark') },
          ]}
        />
        <Segmented
          label={t('settings.digits')}
          value={digits}
          onChange={(value) => update({ digits: value })}
          options={[
            { value: 'latn', label: '0123456789' },
            { value: 'arab', label: '٠١٢٣٤٥٦٧٨٩' },
          ]}
        />
      </View>
      <SectionTitle text={t('gallery.rows')} />
      {galleryOffers.map((card, index) => (
        <OfferRow key={card.id} card={card} index={index} now={GALLERY_NOW} onPress={noop} />
      ))}
      <SectionTitle text={t('gallery.controls')} />
      <View style={styles.block}>
        <Chips
          label={t('offers.filter')}
          value={filter}
          onChange={setFilter}
          options={[
            { value: 'all', label: t('offers.all') },
            { value: 'free', label: t('offers.sakbeh') },
          ]}
        />
        <Button
          reserves
          icon="lock"
          label={t('listing.reserve')}
          note={t('listing.note.accept')}
          onPress={noop}
        />
        <Button icon="camera" label={t('finish.scan')} onPress={noop} />
        <Button disabled label={t('action.save')} onPress={noop} />
        <Button busy label={t('action.save')} onPress={noop} />
        <Button kind="secondary" icon="directions" label={t('listing.directions')} onPress={noop} />
        <Button kind="danger" label={t('claim.cancel')} onPress={noop} />
        <Button kind="quiet" label={t('auth.otherEmail')} onPress={noop} />
        <Field
          numeric
          label={t('post.price')}
          hint={t('post.priceHint')}
          value={amount}
          onChangeText={setAmount}
        />
        <Field numeric label={t('post.price')} error={t('invalid.price')} value="0" onChangeText={noop} />
        <Stepper label={t('post.quantity')} value={quantity} max={6} onChange={setQuantity} />
      </View>
      <SectionTitle text={t('gallery.time')} />
      <View style={styles.block}>
        <parts.TimeLeft left={7} total={8} text={count('time.hoursLeft', 5)} />
        <parts.TimeLeft left={2} total={8} urgent text={count('time.minutesLeft', 50)} />
        <parts.TimeLeft wide left={5} total={8} text={count('time.minutesLeft', 160)} />
      </View>
      <SectionTitle text={t('gallery.handover')} />
      <LiveNumber code="4821" secondsLeft={40} totalSeconds={60} />
      <NumberTiles codes={galleryCodes} onPick={noop} />
      <View style={styles.block} />
      <CodeEntry value={code} length={6} onChange={setCode} />
      <View style={styles.block} />
      <Meeting giver={t('gallery.giver')} receiver={t('gallery.receiver')} together={locked} />
      <View style={styles.block}>
        <Button kind="secondary" label={t('gallery.lock')} onPress={() => setLocked(!locked)} />
      </View>
      <SectionTitle text={t('gallery.type')} />
      <View style={styles.block}>
        <Txt variant="priceHero">{price(1250)}</Txt>
        <Txt variant="title">{t('claim.reserved', { until: t('time.until', { time: '9:15' }) })}</Txt>
        <Txt>{t('listing.look')}</Txt>
        <Txt variant="meta">{t('listing.look')}</Txt>
      </View>
      <SectionTitle text={t('gallery.icons')} />
      <View style={styles.wrap}>
        {(Object.keys(icons) as IconName[]).map((name) => (
          <Icon key={name} name={name} />
        ))}
      </View>
      <SectionTitle text={t('gallery.food')} />
      <View style={styles.wrap}>
        {CATEGORIES.map((slug) => (
          <Image key={slug} source={foodImages[slug]} style={styles.food} />
        ))}
      </View>
      <Empty title={t('feed.empty.title')} body={t('feed.empty.body')} />
      <SectionTitle text={t('gallery.governorates')} />
      <View style={styles.governorates}>
        {governorates.map((item) => (
          <GovernorateRow
            key={item.code}
            item={item}
            selected={item.code === governorate}
            onPress={() => update({ governorate: item.code })}
          />
        ))}
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  block: { padding: space.gutter, gap: space.md },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: space.lg, padding: space.gutter },
  food: { width: 92, height: 92 },
  governorates: { gap: 3 },
});
