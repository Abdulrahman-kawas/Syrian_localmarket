import { useEffect, useEffectEvent } from 'react';
import { useAround } from '@/map/useAround';
import { usePickedPlace } from '@/state/pickedPlace';
import { fillFrom, type AddressForm } from './address';

/**
 * The place of a form, with the streets and shops around it. When the map hands over another one, `fill` gets the
 * change that puts the names known there into the address.
 */
export function usePlace(fill: (change: (address: AddressForm) => AddressForm) => void) {
  const { at, around, set } = usePickedPlace();
  const filled = useEffectEvent(fill);
  useEffect(
    () =>
      usePickedPlace.subscribe((now, before) => {
        if (now.around && now.around !== before.around)
          filled((address) => fillFrom(address, now.around, before.around));
      }),
    [],
  );
  // Set by "where I am now", without looking at the map: the streets are asked for here.
  const found = useAround(around ? null : at, null);
  return { at, set, streets: around?.streets ?? found.streets, near: around?.near ?? found.near };
}
