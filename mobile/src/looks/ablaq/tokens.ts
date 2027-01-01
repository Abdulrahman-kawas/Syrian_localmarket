import { Changa_600SemiBold } from '@expo-google-fonts/changa/600SemiBold';
import { Changa_700Bold } from '@expo-google-fonts/changa/700Bold';
import { IBMPlexSansArabic_400Regular } from '@expo-google-fonts/ibm-plex-sans-arabic/400Regular';
import { IBMPlexSansArabic_600SemiBold } from '@expo-google-fonts/ibm-plex-sans-arabic/600SemiBold';
import { mix } from '@/theme/color';
import type { GovernorateCode } from '@/theme/governorates';
import type { LookTokens, Scheme, ShellColors } from '../types';

/** أبلق: courses of light and dark stone, as in the old houses of Damascus and Aleppo. No shadows, no cards. */
const light: ShellColors = {
  ground: '#ECEEEB',
  band: '#E1E5E2',
  raised: '#F8F9F7',
  ink: '#1D2528',
  inkSoft: '#4C585C',
  line: '#C5CCC9',
  pressed: '#C5CCC9',
  control: '#727E82',
  strong: '#253035',
  onStrong: '#F2F4F1',
  tile: '#F8F9F7',
  onTile: '#1D2528',
  ok: '#1E6644',
  urgent: '#8F4300',
  danger: '#9E1F2C',
  scrim: '#1D2528',
  star: '#B98A1E',
};
const dark: ShellColors = {
  ground: '#1A1F22',
  band: '#21272A',
  raised: '#2A3135',
  ink: '#E3E7E4',
  inkSoft: '#A9B4B5',
  line: '#3B4448',
  pressed: '#3B4448',
  control: '#7F8B8F',
  strong: '#BFC8C4',
  onStrong: '#1A1F22',
  tile: '#BFC8C4',
  onTile: '#1A1F22',
  ok: '#83CBA5',
  urgent: '#F0B27A',
  danger: '#F3A5A5',
  scrim: '#0F1214',
  star: '#D9AE4A',
};

/** a: deep stone. night: the same hue as text in the dark. m: pattern on a. b: the light stone beside it. */
interface Stones {
  a: string;
  night: string;
  m: string;
  b: string;
}
const stones: Record<GovernorateCode, Stones> = {
  'SY-DI': { a: '#1F4E96', night: '#A3C0F2', m: '#4470B4', b: '#86CBBE' },
  'SY-RD': { a: '#A03363', night: '#F1A6C4', m: '#B7547D', b: '#F6B26B' },
  'SY-HL': { a: '#4F6724', night: '#B9D184', m: '#667E3A', b: '#E0A3B4' },
  'SY-HI': { a: '#454C5C', night: '#B9C1D2', m: '#6C7485', b: '#F2B99C' },
  'SY-HM': { a: '#693C70', night: '#D9AEE0', m: '#906397', b: '#93CFC9' },
  'SY-LA': { a: '#0B5E8A', night: '#8CC8EE', m: '#397DA7', b: '#F3C94B' },
  'SY-TA': { a: '#0E6657', night: '#80CDBB', m: '#348373', b: '#F29C86' },
  'SY-ID': { a: '#626014', night: '#D3CE79', m: '#7C792E', b: '#8FCBD6' },
  'SY-RA': { a: '#08676F', night: '#79CDD3', m: '#2E8189', b: '#D3B8E0' },
  'SY-DY': { a: '#23693C', night: '#8FCF9F', m: '#428456', b: '#F1DB86' },
  'SY-HA': { a: '#8C4A1B', night: '#EDB48C', m: '#A7673C', b: '#EBCB74' },
  'SY-DR': { a: '#A8351F', night: '#F5AA98', m: '#BE5842', b: '#B4C2CA' },
  'SY-SU': { a: '#5D3D8F', night: '#C9B2EF', m: '#8266B1', b: '#E7CF87' },
  'SY-QU': { a: '#7D5600', night: '#EDC36A', m: '#976F20', b: '#A8D08D' },
};

const display = 'Changa_600SemiBold';
const displayBold = 'Changa_700Bold';
const body = 'IBMPlexSansArabic_400Regular';
const bodyBold = 'IBMPlexSansArabic_600SemiBold';

export const ablaq: LookTokens = {
  name: 'ablaq',
  fonts: { Changa_600SemiBold, Changa_700Bold, IBMPlexSansArabic_400Regular, IBMPlexSansArabic_600SemiBold },
  colors: { light, dark },
  map: {
    light: {
      land: '#ECEEEB',
      town: '#E1E5E2',
      building: '#D5DBD7',
      green: '#D2DFCD',
      water: '#B9D2DA',
      road: '#F8F9F7',
      edge: '#C5CCC9',
      border: '#727E82',
      label: '#1D2528',
      labelSoft: '#4C585C',
    },
    dark: {
      land: '#1A1F22',
      town: '#21272A',
      building: '#2A3135',
      green: '#1F2B25',
      water: '#16303C',
      road: '#39434A',
      edge: '#14181A',
      border: '#7F8B8F',
      label: '#E3E7E4',
      labelSoft: '#A9B4B5',
    },
  },
  tint: (code: GovernorateCode, scheme: Scheme) => {
    const { a, night, m, b } = stones[code];
    const isDark = scheme === 'dark';
    return {
      deep: a,
      onDeep: '#FFFFFF',
      pattern: m,
      soft: b,
      onSoft: light.ink,
      accent: isDark ? night : a,
      plate: mix(isDark ? dark.band : light.band, b, isDark ? 0.16 : 0.6),
    };
  },
  // Weight 700 belongs to three things only: a governorate's name, a price and the live number. Changa's line
  // height stays at 1.5 or more: at 1.3 the dots of a final ي are cut off.
  type: {
    place: { fontFamily: displayBold, fontSize: 32, lineHeight: 48, max: 1.3 },
    title: { fontFamily: display, fontSize: 25, lineHeight: 38, max: 1.5 },
    heading: { fontFamily: display, fontSize: 18, lineHeight: 28, max: 1.6 },
    body: { fontFamily: body, fontSize: 15, lineHeight: 25, max: 2 },
    bodyBold: { fontFamily: bodyBold, fontSize: 15, lineHeight: 25, max: 2 },
    meta: { fontFamily: body, fontSize: 13, lineHeight: 21, max: 2 },
    metaBold: { fontFamily: bodyBold, fontSize: 13, lineHeight: 21, max: 2 },
    tab: { fontFamily: display, fontSize: 13, lineHeight: 20, max: 1.3 },
    button: { fontFamily: display, fontSize: 20, lineHeight: 30, max: 1.4 },
    price: { fontFamily: displayBold, fontSize: 22, lineHeight: 33, max: 1.5 },
    priceHero: { fontFamily: displayBold, fontSize: 38, lineHeight: 57, max: 1.3 },
    key: { fontFamily: display, fontSize: 32, lineHeight: 48, max: 1.2 },
    tile: { fontFamily: display, fontSize: 36, lineHeight: 52, max: 1.1 },
    live: { fontFamily: displayBold, fontSize: 104, lineHeight: 118, max: 1 },
    tag: { fontFamily: display, fontSize: 16, lineHeight: 27, max: 1.6 },
    input: { fontFamily: body, fontSize: 16, lineHeight: 25, max: 1.6 },
    inputDigits: { fontFamily: display, fontSize: 20, lineHeight: 30, max: 1.6 },
  },
  space: { xs: 4, sm: 8, md: 12, lg: 16, gutter: 18, xl: 24, xxl: 36 },
  size: { touch: 46, button: 60, tab: 62, handoverKey: 84 },
  radius: { control: 4, tag: 0, photo: 0, card: 0, sheet: 0, key: 0 },
  border: { hairline: 1, control: 1.5, selected: 3, dock: 1 },
  seam: 3,
  elevation: { dock: {}, sheet: {}, card: {} },
  motion: { lock: 280, screen: 'slide' },
  nightImageOpacity: 0.85,
  home: { open: 112, closed: 56 },
  filters: 48,
};
