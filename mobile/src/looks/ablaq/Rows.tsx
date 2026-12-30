import { StyleSheet, useWindowDimensions, View } from 'react-native';
import { FoodPhoto } from '@/components/FoodPhoto';
import { Icon } from '@/components/Icon';
import { Press } from '@/components/Press';
import { Txt } from '@/components/Txt';
import { useTheme } from '@/theme/ThemeProvider';
import { radius, space } from '@/theme/tokens';
import type { OfferViewProps, RowProps, TimeLeftProps } from '../types';

const OFFER = 112;

/** One course of the wall: full width, no card. Even and odd courses alternate between the two stones. */
export function Row({ index, onPress, spoken, minHeight = 100, photo, children }: RowProps) {
  const { colors, accent } = useTheme();
  return (
    <Press
      onPress={onPress}
      aria-label={spoken}
      style={[styles.row, { minHeight, backgroundColor: index % 2 ? colors.ground : colors.band }]}
      pressedStyle={{ backgroundColor: colors.pressed }}
      focusStyle={{ outlineWidth: 3, outlineColor: accent, outlineOffset: -3, outlineStyle: 'solid' }}
    >
      <View style={styles.text}>{children}</View>
      {photo}
    </Press>
  );
}

export function Offer(props: OfferViewProps) {
  const { colors, accent } = useTheme();
  const { width } = useWindowDimensions();
  const { price, free, hidden } = props;
  return (
    <Row
      index={props.index}
      onPress={props.onPress}
      spoken={props.spoken}
      minHeight={OFFER}
      photo={
        <FoodPhoto image={props.image} category={props.category} style={{ width: width < 380 ? 108 : 116 }} />
      }
    >
      <Txt variant="heading" numberOfLines={2}>
        {props.title}
      </Txt>
      <View style={styles.line}>
        <View style={styles.where}>
          {props.verified ? <TrustMark kind="verified" /> : null}
          <Txt variant="meta" color={colors.inkSoft} numberOfLines={2} style={styles.shrink}>
            {props.where}
          </Txt>
        </View>
        {props.expiry ? (
          <Txt variant="metaBold" color={colors.urgent} style={styles.whole}>
            {props.expiry}
          </Txt>
        ) : null}
      </View>
      <View style={styles.price}>
        {price ? (
          <>
            <Txt variant="price" color={accent}>
              {price.now}
            </Txt>
            <Txt variant="meta" color={colors.inkSoft} strike numberOfLines={1} style={styles.shrink}>
              {price.was}
            </Txt>
            {price.discount ? <DiscountTag text={price.discount} /> : null}
          </>
        ) : hidden ? (
          <>
            {hidden.discount ? <DiscountTag text={hidden.discount} /> : null}
            <Txt variant="meta" color={colors.inkSoft} numberOfLines={1} style={styles.shrink}>
              {hidden.note}
            </Txt>
          </>
        ) : (
          <>
            <FreeTag text={free.tag} />
            <Txt variant="meta" color={colors.inkSoft} numberOfLines={1} style={styles.shrink}>
              {free.note}
            </Txt>
          </>
        )}
      </View>
      <TimeLeft {...props.time} />
    </Row>
  );
}

/** Time left as a course of stones that empties. Countable at a glance, no ticking clock. */
export function TimeLeft({ left, total, text, urgent, wide, ink }: TimeLeftProps) {
  const { colors } = useTheme();
  const color = ink ?? (urgent ? colors.urgent : left === 0 ? colors.inkSoft : colors.ink);
  const outline = ink ?? (urgent ? colors.urgent : colors.control);
  return (
    <View style={styles.course}>
      <View aria-hidden style={[styles.stones, wide && styles.wide]}>
        {Array.from({ length: total }, (_, i) => (
          <View
            key={i}
            style={[
              wide ? styles.stoneWide : styles.stone,
              { borderColor: outline, backgroundColor: i < left ? color : 'transparent' },
            ]}
          />
        ))}
      </View>
      <Txt variant="metaBold" color={color} numberOfLines={2} style={wide ? undefined : styles.shrink}>
        {text}
      </Txt>
    </View>
  );
}

/** سكبة: the plate you send next door. A stone in the governorate's second colour marks every free meal. */
export function FreeTag({ text }: { text: string }) {
  const { soft, onSoft } = useTheme();
  return (
    <View style={[styles.free, { backgroundColor: soft }]}>
      <Txt variant="tag" color={onSoft} numberOfLines={1}>
        {text}
      </Txt>
    </View>
  );
}

/** A stone with a check for whoever was checked; an outlined one with a phone for a confirmed number. */
export function TrustMark({ kind }: { kind: 'verified' | 'phone' }) {
  const { colors, accent } = useTheme();
  const checked = kind === 'verified';
  return (
    <View
      aria-hidden
      style={[
        styles.mark,
        { borderColor: checked ? accent : colors.control, backgroundColor: checked ? accent : colors.raised },
      ]}
    >
      <Icon
        name={checked ? 'check' : 'phone'}
        size={checked ? 12 : 10}
        color={checked ? colors.ground : colors.inkSoft}
      />
    </View>
  );
}

/** Outlined, so that the filled stone always means "free". */
export function DiscountTag({ text }: { text: string }) {
  const { accent } = useTheme();
  return (
    <View style={[styles.discount, { borderColor: accent }]}>
      <Txt variant="metaBold" color={accent} numberOfLines={1}>
        {text}
      </Txt>
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row' },
  text: {
    flex: 1,
    minWidth: 0,
    paddingStart: space.gutter,
    paddingEnd: space.sm,
    paddingVertical: 5,
    justifyContent: 'center',
  },
  line: { flexDirection: 'row', justifyContent: 'space-between', gap: space.sm, marginTop: -4 },
  where: { flexDirection: 'row', alignItems: 'center', gap: space.xs, flexShrink: 1 },
  mark: {
    width: 18,
    height: 18,
    borderWidth: 1.5,
    borderRadius: radius.tag,
    alignItems: 'center',
    justifyContent: 'center',
  },
  price: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    columnGap: space.sm,
    minHeight: 32,
  },
  shrink: { flexShrink: 1 },
  // The expiry date is never cut; the place gives way.
  whole: { flexShrink: 0 },
  course: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  stones: { flexDirection: 'row', gap: 2 },
  wide: { flex: 1 },
  stone: { width: 10, height: 8, borderWidth: 1.5 },
  stoneWide: { flex: 1, height: 13, borderWidth: 1.5 },
  free: { paddingHorizontal: space.md },
  discount: { borderWidth: 1.5, paddingHorizontal: 5 },
});
