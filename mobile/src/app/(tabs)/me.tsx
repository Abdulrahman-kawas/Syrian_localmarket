import Constants from 'expo-constants';
import { router, type Href } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { DEV_TOOLS } from '@/api/config';
import { useConfig, useMe } from '@/api/queries';
import { parts } from '@/looks/parts';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { Segmented } from '@/components/Choice';
import { Icon } from '@/components/Icon';
import type { IconName } from '@/components/icons';
import { Press } from '@/components/Press';
import { Screen } from '@/components/Screen';
import { SectionTitle } from '@/components/SectionTitle';
import { Ask } from '@/components/Sheet';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { useNow } from '@/lib/useNow';
import { useOutbox } from '@/state/outbox';
import { usePreferences } from '@/state/preferences';
import { useSession, useUser } from '@/state/session';
import { useTheme } from '@/theme/ThemeProvider';
import { border, size, space } from '@/theme/tokens';

export default function MeScreen() {
  const i18n = useI18n();
  const { t, number, language } = i18n;
  const { gov, colors } = useTheme();
  const stored = useUser();
  const fetched = useMe().data;
  const me = stored ? (fetched ?? stored) : null;
  const now = useNow();
  const app = useConfig()?.app;
  const signOut = useSession((s) => s.signOut);
  const waiting = useOutbox((s) => s.queue.length > 0);
  const [leaving, setLeaving] = useState(false);
  const shops = me?.providers.filter((provider) => provider.kind !== 'individual') ?? [];
  const until = (at: string) => i18n.moment(new Date(at), now);

  return (
    <Screen root flush title={me ? me.first_name : t('tab.me')}>
      {me ? (
        <>
          <View style={[styles.counts, { backgroundColor: colors.band }]}>
            <Count n={number(me.completed_handovers)} label={t('me.handovers')} />
            <Count n={number(me.completed_pickups)} label={t('me.pickups')} />
          </View>
          {me.free_paused_until ? (
            <Banner kind="urgent" text={t('me.paused', { time: until(me.free_paused_until) })} />
          ) : null}
          {me.home_claims_paused_until ? (
            <Banner kind="urgent" text={t('me.homePaused', { time: until(me.home_claims_paused_until) })} />
          ) : null}
          <Line icon="alert" label={t('me.notices')} badge={me.unread_notices} to="/notices" />
          <Line icon="me" label={t('me.account')} to="/account" />
          <SectionTitle text={t('me.shops')} />
          {shops.map((shop) => (
            <Line
              key={shop.id}
              icon="shop"
              label={shop.name ?? ''}
              to={{ pathname: '/provider/[id]', params: { id: shop.id } }}
            />
          ))}
          <Line icon="plus" label={t('shop.new')} to="/provider/new" />
        </>
      ) : (
        <View style={styles.block}>
          <Txt>{t('me.signedOut')}</Txt>
          <Button label={t('auth.login')} onPress={() => router.push('/auth/sign-in')} />
          <Button kind="secondary" label={t('auth.signup')} onPress={() => router.push('/auth/sign-up')} />
        </View>
      )}
      <SectionTitle text={t('settings.title')} />
      <Settings />
      <Line icon="pin" label={t('me.governorate')} note={gov.name[language]} to="/place" />
      {me ? <Line icon="shield" label={t('me.blocks')} to="/blocks" /> : null}
      {DEV_TOOLS ? <Line icon="tiles" label={t('gallery.type')} to="/gallery" /> : null}
      <View style={styles.block}>
        {me ? <Button kind="secondary" label={t('me.signOut')} onPress={() => setLeaving(true)} /> : null}
        <Txt variant="meta" color={colors.inkSoft} align="center">
          {`${app ? (language === 'ar' ? app.name_ar : app.name_en) : ''} ${t('settings.version', { version: Constants.expoConfig?.version ?? '' })}`}
        </Txt>
      </View>
      <parts.Edge />
      <Ask
        danger
        open={leaving}
        title={t('me.signOut')}
        body={t(waiting ? 'me.signOut.queued' : 'me.signOut.ask')}
        yes={t('me.signOut')}
        // A handover that exists only on this phone would be lost.
        disabled={waiting}
        onYes={() => {
          setLeaving(false);
          void signOut();
        }}
        onClose={() => setLeaving(false)}
      />
    </Screen>
  );
}

function Count({ n, label }: { n: string; label: string }) {
  const { accent } = useTheme();
  return (
    <View style={styles.count}>
      <Txt variant="priceHero" color={accent} align="center">
        {n}
      </Txt>
      <Txt align="center">{label}</Txt>
    </View>
  );
}

interface LineProps {
  icon: IconName;
  label: string;
  note?: string;
  badge?: number;
  to: Href;
}

function Line({ icon, label, note, badge, to }: LineProps) {
  const { colors, accent } = useTheme();
  const { number } = useI18n();
  return (
    <Press
      onPress={() => router.push(to)}
      style={[styles.line, { borderColor: colors.line }]}
      pressedStyle={{ backgroundColor: colors.pressed }}
      focusStyle={{ outlineWidth: 3, outlineColor: accent, outlineOffset: -3, outlineStyle: 'solid' }}
    >
      <Icon name={icon} color={accent} />
      <Txt variant="bodyBold" style={styles.lineText}>
        {label}
      </Txt>
      {note ? <Txt color={colors.inkSoft}>{note}</Txt> : null}
      {badge ? (
        <Txt variant="heading" color={accent}>
          {number(badge)}
        </Txt>
      ) : null}
      <Icon name="next" size={18} color={colors.inkSoft} />
    </Press>
  );
}

function Settings() {
  const { t } = useI18n();
  const { language, themeMode, digits, update } = usePreferences();
  return (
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
          { value: 'system', label: t('settings.theme.system') },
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
  );
}

const styles = StyleSheet.create({
  counts: { flexDirection: 'row', paddingVertical: space.sm },
  count: { flex: 1 },
  block: { padding: space.gutter, gap: space.md },
  line: {
    minHeight: size.button,
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.md,
    paddingHorizontal: space.gutter,
    borderTopWidth: border.hairline,
  },
  lineText: { flex: 1 },
});
