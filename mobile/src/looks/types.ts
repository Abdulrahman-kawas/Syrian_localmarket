import type { ReactNode } from 'react';
import type { ViewStyle } from 'react-native';
import type { SharedValue } from 'react-native-reanimated';
import type { Category, Image } from '@/api/types';
import type { IconName } from '@/components/icons';
import type { Governorate, GovernorateCode } from '@/theme/governorates';

/**
 * A look is everything the eye sees and nothing the app does. To add one: copy the folder of an existing look,
 * change its two files `tokens.ts` and `parts.tsx`, and add its name in `looks/index.ts` and `looks/parts.ts`.
 * `looks/looks.test.ts` then checks its contrast, touch sizes and completeness in both themes.
 */
export type Scheme = 'light' | 'dark';

/** Colours that do not change with the governorate. */
export interface ShellColors {
  /** Ground of every screen. */
  ground: string;
  /** Second ground: every other row, quiet blocks, keypad keys. */
  band: string;
  /** What lies on top: fields, bars, sheets' inputs. */
  raised: string;
  ink: string;
  inkSoft: string;
  /** Hairline between things. Decorative only. */
  line: string;
  /** What anything turns to under a finger. */
  pressed: string;
  /** Outline of anything that can be pressed or typed in (3:1 on every ground). */
  control: string;
  /** Fill of the main button and of the chosen segment. */
  strong: string;
  onStrong: string;
  /** Ground and digits of the nine number tiles: pale in both themes, because their pictures are dark. */
  tile: string;
  onTile: string;
  ok: string;
  urgent: string;
  danger: string;
  /** Darkens the screen behind a sheet. */
  scrim: string;
  /** The gold stars in the name drawn as a picture. Nothing is said by them alone. */
  star: string;
}

/** The street map, quiet enough that offers are the loudest thing on it. */
export interface MapColors {
  land: string;
  /** Built-up areas. */
  town: string;
  building: string;
  green: string;
  water: string;
  road: string;
  /** Edge of a road, so that pale roads show on pale land. */
  edge: string;
  border: string;
  /** Names of places, and of streets and landmarks. Readable on all of the above. */
  label: string;
  labelSoft: string;
}

/** What one governorate's colours become in this look. Each `on…` is readable on its partner (4.5:1). */
export interface Tint {
  /** Large fill: home header, picker, ground of the receipt. */
  deep: string;
  onDeep: string;
  /** The craft pattern drawn on `deep`; `onDeep` stays readable over it. */
  pattern: string;
  /** Small fill: free tag, badges, live number, map pins of free meals. */
  soft: string;
  onSoft: string;
  /** Text and icons on `ground`, `band` and `raised`. */
  accent: string;
  /** Quiet ground behind a food drawing. */
  plate: string;
}

export type TypeVariant =
  | 'place'
  | 'title'
  | 'heading'
  | 'body'
  | 'bodyBold'
  | 'meta'
  | 'metaBold'
  | 'tab'
  | 'button'
  | 'price'
  | 'priceHero'
  | 'key'
  | 'tile'
  | 'live'
  | 'tag'
  | 'input'
  | 'inputDigits';

export interface TypeStyle {
  fontFamily: string;
  fontSize: number;
  lineHeight: number;
  letterSpacing?: number;
  /** Caps the phone's font-size setting where a layout would break; never below 1.3 for words. */
  max: number;
}

export interface LookTokens {
  name: string;
  /** Font files by family name, loaded before the first screen. */
  fonts: Record<string, number>;
  colors: Record<Scheme, ShellColors>;
  map: Record<Scheme, MapColors>;
  tint: (code: GovernorateCode, scheme: Scheme) => Tint;
  type: Record<TypeVariant, TypeStyle>;
  space: Record<'xs' | 'sm' | 'md' | 'lg' | 'gutter' | 'xl' | 'xxl', number>;
  size: Record<'touch' | 'button' | 'tab' | 'handoverKey', number>;
  radius: Record<'control' | 'tag' | 'photo' | 'card' | 'sheet' | 'key', number>;
  /** `selected` is the thicker edge of a chosen or focused control. It grows inwards. */
  border: Record<'hairline' | 'control' | 'selected' | 'dock', number>;
  /** Gap between keypad keys, number tiles and governorates. */
  seam: number;
  elevation: Record<'dock' | 'sheet' | 'card', ViewStyle>;
  /** Milliseconds. 0 switches a movement off; the phone's "reduce motion" setting always does. */
  motion: { lock: number; screen: 'slide' | 'fade' | 'none' };
  /** Takes the glare off photos and drawings at night. */
  nightImageOpacity: number;
  /** Heights of the home header above the filters: at rest, and once the list has moved. */
  home: { open: number; closed: number };
  /** Height of the filter row under it. */
  filters: number;
}

/** Everything a part needs to draw, already in words of the right language. Parts hold no logic. */
export interface OfferViewProps {
  index: number;
  spoken: string;
  onPress: () => void;
  title: string;
  /** Distance, place, and how many times this giver has dealt. */
  where: string;
  /** An admin has checked the giver: `TrustMark` stands before `where`. */
  verified: boolean;
  /** Set only when the date is near. */
  expiry: string | null;
  /** `null`: a free meal. */
  price: { now: string; was: string; discount: string | null } | null;
  free: { tag: string; note: string };
  /** For visitors, in place of a price: the discount, and that the price comes after signing in. */
  hidden?: { discount: string | null; note: string };
  time: TimeLeftProps;
  image: Image | null;
  category: Category;
}

export interface TimeLeftProps {
  /** Filled steps out of `total`. */
  left: number;
  total: number;
  /** The words that say the same thing. Always shown: colour and shape never speak alone. */
  text: string;
  urgent?: boolean;
  /** Stretches across the screen; the small one sits in a row. */
  wide?: boolean;
  /** Fixed colour, for use on a tint. */
  ink?: string;
}

export interface RowProps {
  index: number;
  onPress: () => void;
  spoken?: string;
  minHeight?: number;
  /** Stands at the end side and fills the height. */
  photo?: ReactNode;
  children: ReactNode;
}

export interface ScreenHeaderProps {
  title: string;
  back?: { label: string; onPress: () => void };
  action?: ReactNode;
  /** On a wide window the words keep to the column of the content below. */
  column?: number;
}

export interface HomeHeaderProps {
  governorate: string;
  summary: string;
  onPlace: () => void;
  actions: { icon: IconName; label: string; onPress: () => void }[];
  /** Scroll offset of the list below; absent where nothing scrolls. */
  offset?: SharedValue<number>;
  /** The filters: under the header, and moving with it. */
  children?: ReactNode;
}

export interface TabBarProps {
  tabs: { name: string; label: string; spoken: string; icon: IconName; badge: string | null }[];
  current: string;
  onPress: (name: string) => void;
  /** On a wide window: a rail along the side instead of a bar below. */
  rail: boolean;
}

export interface MainButtonProps {
  label: string;
  note?: string;
  icon?: IconName;
  spoken: string;
  off: boolean;
  busy: boolean;
  /** The button that reserves: a look may mark the moment two people meet. */
  reserves?: boolean;
  onPress: () => void;
}

export interface ChipProps {
  label: string;
  on: boolean;
  onPress: () => void;
}

export interface GovernorateViewProps {
  item: Governorate;
  name: string;
  craft: string;
  spoken: string;
  selected: boolean;
  onPress: () => void;
}

export interface MeetingProps {
  /** "From" and "to", and the two names. */
  from: string;
  giver: string;
  to: string;
  receiver: string;
  /** True once both sides agree that the food changed hands. */
  together: boolean;
  onTogether?: () => void;
}

export interface ReceiptViewProps {
  meeting: ReactNode;
  title: string;
  /** Warnings and facts. */
  children: ReactNode;
}

/** The few components whose shape, not only colour, may differ from look to look. */
export interface LookParts {
  Offer: (props: OfferViewProps) => ReactNode;
  Row: (props: RowProps) => ReactNode;
  TimeLeft: (props: TimeLeftProps) => ReactNode;
  FreeTag: (props: { text: string }) => ReactNode;
  DiscountTag: (props: { text: string }) => ReactNode;
  /**
   * Beside a name. "verified" is filled and has a check; "phone" is weaker: an outline with another drawing. The
   * words next to it say the same, so it is hidden from screen readers.
   */
  TrustMark: (props: { kind: 'verified' | 'phone' }) => ReactNode;
  ScreenHeader: (props: ScreenHeaderProps) => ReactNode;
  HomeHeader: (props: HomeHeaderProps) => ReactNode;
  TabBar: (props: TabBarProps) => ReactNode;
  MainButton: (props: MainButtonProps) => ReactNode;
  Chip: (props: ChipProps) => ReactNode;
  GovernorateView: (props: GovernorateViewProps) => ReactNode;
  Meeting: (props: MeetingProps) => ReactNode;
  Receipt: (props: ReceiptViewProps) => ReactNode;
  /** One course of the governorate's craft pattern: under a photo, in an empty state. */
  PatternBand: (props: { height?: number }) => ReactNode;
  /** The thin edge on top of a sheet. May draw nothing. */
  Edge: () => ReactNode;
}
