import { Linking, Platform } from 'react-native';
import type { Point } from '@/api/types';

const open = (url: string) => void Linking.openURL(url).catch(() => {});

export const callPhone = (phone: string) => open(`tel:${phone}`);

/** Hands the place to whichever map app the phone has. */
export function openDirections({ lat, lng }: Point, label: string): void {
  const at = `${lat},${lng}`;
  const name = encodeURIComponent(label);
  if (Platform.OS === 'android') open(`geo:${at}?q=${at}(${name})`);
  else if (Platform.OS === 'ios') open(`http://maps.apple.com/?daddr=${at}&q=${name}`);
  else open(`https://www.openstreetmap.org/?mlat=${lat}&mlon=${lng}#map=17/${lat}/${lng}`);
}
