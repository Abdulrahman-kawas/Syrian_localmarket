import type { Provider } from '@/api/types';
import { trust } from '@/test/fixtures';
import { emptyAddress } from './address';
import { checkShop, emptyShop, farMove, shopFields, toProvider, type ShopFields } from './shopForm';

const HERE = { lat: 33.51380012, lng: 36.29850049 };
const bakery = (over: Partial<ShopFields> = {}): ShopFields => ({
  ...emptyShop,
  name: ' فرن الأمل ',
  kind: 'bakery',
  address: { ...emptyAddress, street: 'شارع بغداد', building: '12' },
  ...over,
});
const wrong = (form: ShopFields, isNew = true) => Object.keys(checkShop(form, HERE, isNew)).sort();

describe('a shop on its way to the map', () => {
  it('needs a name, a kind, a place, and a street or a landmark', () => {
    expect(wrong(bakery())).toEqual([]);
    expect(Object.keys(checkShop(emptyShop, null, true)).sort()).toEqual([
      'address',
      'kind',
      'name',
      'place',
    ]);
    expect(wrong(bakery({ address: { ...emptyAddress, landmark: 'جنب الجامع' } }))).toEqual([]);
    expect(checkShop(bakery({ address: emptyAddress }), HERE, true).address).toBe('invalid.address');
  });
  it('from before addresses had parts can still be changed', () => {
    expect(wrong(bakery({ address: emptyAddress }), false)).toEqual([]);
  });
  it('has its phone number in its own field, not in the address', () => {
    const address = { ...emptyAddress, landmark: '0933123456' };
    expect(checkShop(bakery({ address }), HERE, false).address).toBe('invalid.addressNumber');
    expect(wrong(bakery({ phone: '123' }))).toEqual(['phone']);
  });
  it('is sent in parts, with a point of about ten centimetres', () => {
    expect(toProvider(bakery({ phone: '011 222 3333' }), 'bakery', HERE)).toEqual({
      name: 'فرن الأمل',
      kind: 'bakery',
      lat: 33.5138,
      lng: 36.2985,
      address: { street: 'شارع بغداد', building: '12', floor: null, landmark: null, quarter: null },
      phone: '+963112223333',
      phone_public: true,
      photo_media_id: null,
    });
  });
});

describe('a shop that is changed', () => {
  const shop = (over: Partial<Provider> = {}) =>
    ({
      name: 'فرن الأمل',
      kind: 'bakery',
      location: { lat: 33.5138, lng: 36.2985 },
      address: null,
      address_note: 'جنب الجامع',
      phone: null,
      photo: null,
      trust: trust({ verified: true }),
      ...over,
    }) as Provider;
  it('keeps the line it had as its landmark', () => {
    expect(shopFields(shop()).address).toEqual({ ...emptyAddress, landmark: 'جنب الجامع' });
  });
  it('is checked again only when it was checked and moved by more than 100 metres', () => {
    const north = (metres: number) => ({ lat: 33.5138 + metres / 111_320, lng: 36.2985 });
    expect(farMove(shop(), north(95))).toBeNull();
    expect(farMove(shop(), north(150))).toBeCloseTo(150, 0);
    expect(farMove(shop({ trust: trust({ verified: false }) }), north(150))).toBeNull();
    expect(farMove(shop(), null)).toBeNull();
  });
});
