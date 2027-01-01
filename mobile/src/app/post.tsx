import { useMutation } from '@tanstack/react-query';
import { Image } from 'expo-image';
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { isOffline } from '@/api/client';
import { api } from '@/api/endpoints';
import { putListing, useCategories, useConfig, useMe, useProvider } from '@/api/queries';
import { CATEGORIES, CONTAINS, type Image as ApiImage } from '@/api/types';
import { AddressFields } from '@/components/AddressFields';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { Segmented } from '@/components/Choice';
import { ErrorNote } from '@/components/ErrorNote';
import { Field } from '@/components/Field';
import { foodImages } from '@/components/foodImages';
import { Group } from '@/components/Group';
import { OneOf, SomeOf, Toggle } from '@/components/Options';
import { PhotoPicker } from '@/components/PhotoPicker';
import { PlaceField } from '@/components/PlaceField';
import { Press } from '@/components/Press';
import { Screen } from '@/components/Screen';
import { ShopStanding } from '@/components/ShopStanding';
import { SignInFirst } from '@/components/SignInFirst';
import { Stepper } from '@/components/Stepper';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { serverNow } from '@/lib/clock';
import { newId } from '@/lib/ids';
import {
  checkForm,
  discountOf,
  emptyForm,
  endChoices,
  isWorthKeeping,
  mostOf,
  oldPoundsGuess,
  parseDraft,
  startChoices,
  takeProduct,
  toListing,
  usualEnd,
  type Field as FormField,
  type OfferForm,
} from '@/lib/offerForm';
import { standingOf } from '@/lib/standing';
import { useNow } from '@/lib/useNow';
import { usePlace } from '@/lib/usePlace';
import { useProducts } from '@/lib/useProducts';
import { kv } from '@/state/kv';
import { onSignOut, useUser } from '@/state/session';
import { useTheme } from '@/theme/ThemeProvider';
import { border, size, space } from '@/theme/tokens';

const DRAFT = 'post.draft.v1';
onSignOut(() => kv.set(DRAFT, ''));
const HOME = 'home';

export default function PostScreen() {
  const { t } = useI18n();
  const user = useUser();
  if (user) return <PostForm />;
  return (
    <Screen flush title={t('post.title')}>
      <SignInFirst title="post.title" body="auth.needed" next="/post" />
    </Screen>
  );
}

function PostForm() {
  const i18n = useI18n();
  const { t, price: money, moment } = i18n;
  const { colors } = useTheme();
  const params = useLocalSearchParams<{ provider?: string }>();
  const now = useNow();
  const stored = useUser();
  const fetched = useMe().data;
  const providers = (fetched ?? stored)?.providers ?? [];
  const shops = providers.filter((provider) => provider.kind !== 'individual');
  const limits = useConfig()?.limits;
  const hints = useCategories();
  const [draft] = useState(() => parseDraft(kv.get(DRAFT), serverNow()));
  const [restored, setRestored] = useState(draft !== null);
  const [form, setForm] = useState<OfferForm>(() => ({
    ...(draft ?? emptyForm),
    ...(params.provider ? { providerId: params.provider } : {}),
  }));
  const [photos, setPhotos] = useState<ApiImage[]>([]);
  const [checked, setChecked] = useState(false);
  const [more, setMore] = useState(false);
  const [priceSure, setPriceSure] = useState(false);
  const place = usePlace((fill) => setForm((old) => ({ ...old, address: fill(old.address) })));
  const key = useRef<string | null>(null);

  const set = (patch: Partial<OfferForm>) => {
    key.current = null;
    setForm((old) => ({ ...old, ...patch }));
  };
  useEffect(() => {
    kv.set(DRAFT, isWorthKeeping(form) ? JSON.stringify(form) : '');
  }, [form]);

  const shop = shops.find((provider) => provider.id === form.providerId);
  const home = !shop;
  const sale = form.type === 'sale';
  const end = form.end ?? usualEnd(now, form.start, home);
  const problems = checkForm({ ...form, end }, home, place.at, now);
  const wrong = (field: FormField) => {
    const problem = checked ? problems[field] : undefined;
    return problem && t(problem.key, { n: problem.n ?? 0 });
  };
  const hintMax = Number(hints?.find((item) => item.slug === form.category)?.price_hint_max ?? 0);
  const guess = priceSure ? null : oldPoundsGuess(form, shop?.kind ?? 'individual', hintMax);
  const discount = discountOf(form);
  const suggestions = useProducts(form.title, form.productId === null && form.title.trim() !== '');
  // A shop past its date: better to learn that now than after filling everything in.
  const work = useProvider(shop?.id ?? '').data;
  const stopped = shop && work && standingOf(work, now).state === 'stopped' ? work : null;

  const publish = useMutation({
    mutationFn: () =>
      api.createListing(
        toListing(
          { ...form, end, providerId: shop?.id ?? null },
          home,
          place.at,
          photos.map((photo) => photo.id),
          serverNow(),
        ),
        (key.current ??= newId()),
      ),
    onSuccess: (listing) => {
      putListing(listing);
      kv.set(DRAFT, '');
      place.set(null);
      router.replace({ pathname: '/offer/[id]', params: { id: listing.id, just: '1' } });
    },
    onError: (error) => {
      if (!isOffline(error)) key.current = null;
    },
  });
  const submit = () => {
    setChecked(true);
    if (Object.keys(problems).length === 0 && guess === null) publish.mutate();
  };
  const firstProblem = checked ? Object.values(problems)[0] : undefined;

  return (
    <Screen
      title={t('post.title')}
      dock={
        stopped ? undefined : (
          <>
            {firstProblem ? (
              <Banner kind="error" text={t(firstProblem.key, { n: firstProblem.n ?? 0 })} />
            ) : (
              <ErrorNote error={publish.error} />
            )}
            <Button icon="give" label={t('post.submit')} busy={publish.isPending} onPress={submit} />
          </>
        )
      }
    >
      {restored ? (
        <View style={styles.group}>
          <Banner text={t('post.draft')} />
          <Button
            kind="quiet"
            label={t('post.draftClear')}
            onPress={() => {
              setForm(emptyForm);
              setRestored(false);
            }}
          />
        </View>
      ) : null}

      <Group>
        <Segmented
          label={t('post.type')}
          value={form.type}
          onChange={(type) => set({ type })}
          options={[
            { value: 'free', label: t('post.free') },
            { value: 'sale', label: t('post.sale') },
          ]}
        />
        <Txt color={colors.inkSoft}>{t(sale ? 'post.saleBody' : 'post.freeBody')}</Txt>
      </Group>

      {shops.length > 0 ? (
        <Group title={t('post.as')}>
          <OneOf
            label={t('post.as')}
            value={shop?.id ?? HOME}
            onChange={(id) => set({ providerId: id === HOME ? null : id })}
            options={[
              ...shops.map((provider) => ({ value: provider.id, label: provider.name ?? '' })),
              { value: HOME, label: t('post.asHome') },
            ]}
          />
        </Group>
      ) : null}

      {stopped ? (
        <ShopStanding shop={stopped} />
      ) : (
        <>
          <Field
            label={t('post.what')}
            placeholder={t('post.whatHint')}
            value={form.title}
            // Changed by hand it is somebody's own words again.
            onChangeText={(title) => set({ title, productId: null })}
            error={wrong('title')}
            maxLength={80}
            autoCorrect={false}
          />
          {suggestions.length > 0 ? (
            <View role="list" aria-label={t('post.suggestions')} style={styles.suggestions}>
              {suggestions.map((product) => (
                <Press
                  key={product.id}
                  onPress={() => set(takeProduct(product, i18n.language))}
                  style={[styles.suggestion, { borderColor: colors.line, backgroundColor: colors.raised }]}
                  pressedStyle={{ backgroundColor: colors.pressed }}
                >
                  <Txt variant="bodyBold" numberOfLines={1} style={styles.half}>
                    {i18n.language === 'ar' ? product.name_ar : product.name_en}
                  </Txt>
                  <Txt variant="meta" color={colors.inkSoft} numberOfLines={1}>
                    {t(`category.${product.category}`)}
                  </Txt>
                </Press>
              ))}
            </View>
          ) : null}

          <Group title={t('post.category')} error={wrong('category')}>
            <OneOf
              grid
              label={t('post.category')}
              value={form.category}
              onChange={(category) => set({ category })}
              options={CATEGORIES.map((slug) => ({
                value: slug,
                label: t(`category.${slug}`),
                picture: <Image source={foodImages[slug]} style={styles.food} contentFit="contain" />,
              }))}
            />
          </Group>

          <Group title={t('post.photo')} hint={photos.length ? undefined : t('post.photoHint')}>
            <PhotoPicker photos={photos} max={limits?.max_images ?? 5} onChange={setPhotos} />
          </Group>

          {sale ? (
            <>
              <View style={styles.pair}>
                <View style={styles.half}>
                  <Field
                    label={t('post.originalPrice')}
                    hint={t('post.priceHint')}
                    value={form.originalPrice}
                    onChangeText={(originalPrice) => {
                      setPriceSure(false);
                      set({ originalPrice });
                    }}
                    error={wrong('originalPrice')}
                    inputMode="decimal"
                  />
                </View>
                <View style={styles.half}>
                  <Field
                    label={t('post.price')}
                    hint={
                      discount !== null && discount > 0
                        ? t('post.priceDiscount', { n: discount })
                        : t('post.priceHint')
                    }
                    value={form.price}
                    onChangeText={(price) => set({ price })}
                    error={wrong('price')}
                    inputMode="decimal"
                  />
                </View>
              </View>
              {guess !== null && form.category ? (
                <Group>
                  <Banner
                    kind="urgent"
                    text={t('post.priceQuestion', { price: money(guess).replace(/[^\d٠-٩.,]/g, '') })}
                  />
                  <Button
                    kind="secondary"
                    label={t('post.priceFix', { price: money(guess) })}
                    onPress={() => {
                      const reduced = Number(form.price);
                      set({
                        originalPrice: String(guess),
                        price: reduced > guess ? String(reduced / 100) : form.price,
                      });
                    }}
                  />
                  <Button kind="quiet" label={t('post.priceKeep')} onPress={() => setPriceSure(true)} />
                </Group>
              ) : null}
              <View style={styles.pair}>
                <View style={styles.half}>
                  <Field
                    numeric
                    label={t('post.quantity')}
                    value={form.quantity}
                    onChangeText={(quantity) => set({ quantity })}
                    error={wrong('quantity')}
                    hint={home ? t('post.sell.home') : undefined}
                    maxLength={5}
                  />
                </View>
                <View style={styles.half}>
                  <Field
                    label={t('post.unit')}
                    hint={t('post.unitHint')}
                    value={form.unit}
                    onChangeText={(unit) => set({ unit })}
                    maxLength={30}
                  />
                </View>
              </View>
            </>
          ) : (
            <>
              {home ? (
                <Counter
                  title={t('post.portions')}
                  hint={t('post.portionsHint')}
                  value={form.portions}
                  max={mostOf(form, home)}
                  onChange={(portions) => set({ portions })}
                />
              ) : (
                // A restaurant with 200 meals does not want to press plus 199 times.
                <Field
                  numeric
                  label={t('post.portions')}
                  hint={t('post.portionsHint')}
                  value={form.portions ? String(form.portions) : ''}
                  onChangeText={(portions) => set({ portions: Number(portions) })}
                  error={wrong('quantity')}
                  maxLength={3}
                />
              )}
              <Counter
                title={t('post.feeds')}
                value={form.feeds}
                max={50}
                onChange={(feeds) => set({ feeds })}
              />
            </>
          )}

          {form.category === 'cooked' ? (
            <Group title={t('post.cookedAt')} error={wrong('cookedAt')}>
              <OneOf
                label={t('post.cookedAt')}
                value={form.cookedAgo}
                onChange={(cookedAgo) => set({ cookedAgo })}
                options={[
                  { value: '0', label: t('post.cooked.now') },
                  { value: '2', label: t('post.cooked.2') },
                  { value: '6', label: t('post.cooked.6') },
                  { value: '12', label: t('post.cooked.12') },
                ]}
              />
            </Group>
          ) : null}

          <Group title={t('post.contains')} hint={t('post.containsHint')}>
            <SomeOf
              label={t('post.contains')}
              values={form.contains}
              onChange={(contains) => set({ contains })}
              options={CONTAINS.map((item) => ({ value: item, label: t(`contains.${item}`) }))}
            />
          </Group>

          <Group title={t('post.expiry')} error={wrong('expiry')}>
            <OneOf
              label={t('post.expiryClass')}
              value={form.expiryClass ?? 'none'}
              onChange={(value) => set({ expiryClass: value === 'none' ? null : value })}
              options={[
                { value: 'none', label: t('post.expiryNone') },
                { value: 'best_before', label: t('post.best_before') },
                { value: 'use_by', label: t('post.use_by') },
              ]}
            />
            {form.expiryClass ? (
              <View style={styles.pair}>
                {(['day', 'month', 'year'] as const).map((part) => (
                  <View key={part} style={styles.half}>
                    <Field
                      numeric
                      label={t(
                        part === 'day'
                          ? 'post.expiryDay'
                          : part === 'month'
                            ? 'post.expiryMonth'
                            : 'post.expiryYear',
                      )}
                      value={form[part]}
                      onChangeText={(value) => set({ [part]: value })}
                      maxLength={part === 'year' ? 4 : 2}
                    />
                  </View>
                ))}
              </View>
            ) : null}
          </Group>

          <Group title={t('post.start')}>
            <OneOf
              label={t('post.start')}
              value={form.start ?? 'now'}
              onChange={(value) => set({ start: value === 'now' ? null : value, end: null })}
              options={[
                { value: 'now', label: t('post.start.now') },
                ...startChoices(now).map((at) => ({ value: at, label: moment(new Date(at), now) })),
              ]}
            />
          </Group>
          <Group title={t('post.end')} error={wrong('window')}>
            <OneOf
              label={t('post.end')}
              value={end}
              onChange={(value) => set({ end: value })}
              options={endChoices(now, form.start, home, form.end).map((at) => ({
                value: at,
                label: moment(new Date(at), now),
              }))}
            />
          </Group>

          {home ? (
            <>
              <Group title={t('post.place')}>
                <Segmented
                  label={t('post.place')}
                  value={form.place}
                  onChange={(value) => set({ place: value })}
                  options={[
                    { value: 'landmark', label: t('post.place.landmark') },
                    { value: 'door', label: t('post.place.door') },
                  ]}
                />
              </Group>
              <PlaceField hint={t('post.location.private')} error={wrong('location')} />
              <AddressFields
                door={form.place === 'door'}
                value={form.address}
                onChange={(address) => set({ address })}
                streets={place.streets}
                error={wrong('address')}
              />
              {form.place === 'landmark' ? (
                <Toggle
                  label={t('post.autoAccept')}
                  hint={t('post.autoAcceptHint')}
                  value={form.autoAccept}
                  onChange={(autoAccept) => set({ autoAccept })}
                />
              ) : null}
            </>
          ) : null}

          {sale ? null : (
            <Group title={t('post.hold')}>
              <Segmented
                label={t('post.hold')}
                value={form.hold}
                onChange={(hold) => set({ hold })}
                options={(['30', '60', '120', '180'] as const).map((value) => ({
                  value,
                  label: t(`post.hold.${value}`),
                }))}
              />
            </Group>
          )}

          {more ? (
            <>
              <Field
                multiline
                label={t('common.optional', { label: t('post.description') })}
                value={form.description}
                onChangeText={(description) => set({ description })}
                maxLength={1000}
              />
              <Field
                label={t('common.optional', { label: t('post.storage') })}
                value={form.storage}
                onChangeText={(storage) => set({ storage })}
                maxLength={300}
              />
              {sale ? (
                <Field
                  numeric
                  label={t('common.optional', { label: t('post.maxPerPerson') })}
                  value={form.maxPerPerson}
                  onChangeText={(maxPerPerson) => set({ maxPerPerson })}
                  maxLength={5}
                />
              ) : null}
            </>
          ) : (
            <Button kind="quiet" label={t('post.more')} onPress={() => setMore(true)} />
          )}
        </>
      )}
    </Screen>
  );
}

interface CounterProps {
  title: string;
  hint?: string;
  value: number;
  max: number;
  onChange: (value: number) => void;
}

function Counter({ title, hint, value, max, onChange }: CounterProps) {
  const { colors } = useTheme();
  return (
    <View style={styles.counter}>
      <View style={styles.half}>
        <Txt variant="bodyBold">{title}</Txt>
        {hint ? (
          <Txt variant="meta" color={colors.inkSoft}>
            {hint}
          </Txt>
        ) : null}
      </View>
      <Stepper label={title} value={Math.min(value, max)} max={max} onChange={onChange} />
    </View>
  );
}

const styles = StyleSheet.create({
  group: { gap: space.md },
  pair: { flexDirection: 'row', gap: space.md },
  half: { flex: 1, minWidth: 0 },
  counter: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  food: { width: 62, height: 62 },
  suggestions: { marginTop: -space.md },
  suggestion: {
    minHeight: size.touch,
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.sm,
    paddingHorizontal: space.md,
    borderBottomWidth: border.hairline,
  },
});
