import { emptyAddress } from './address';
import {
  checkForm,
  discountOf,
  emptyForm,
  endChoices,
  oldPoundsGuess,
  parseDraft,
  toListing,
  usualEnd,
  type OfferForm,
} from './offerForm';

const NOW = new Date('2026-12-30T10:10:00Z');
const HERE = { lat: 33.51380012, lng: 36.29850049 };
const plate = (over: Partial<OfferForm> = {}): OfferForm => ({
  ...emptyForm,
  title: 'مجدّرة',
  category: 'cooked',
  cookedAgo: '2',
  address: { ...emptyAddress, landmark: 'قدام الصيدلية' },
  end: '2026-12-30T14:00:00Z',
  ...over,
});
const sale = (over: Partial<OfferForm> = {}): OfferForm => ({
  ...emptyForm,
  type: 'sale',
  providerId: 'shop-1',
  title: 'خبز عربي',
  category: 'bread',
  quantity: '6',
  originalPrice: '٨٠',
  price: '40',
  end: '2026-12-30T18:00:00Z',
  ...over,
});
const wrong = (form: OfferForm, home: boolean) => Object.keys(checkForm(form, home, HERE, NOW));

describe('what an offer needs', () => {
  it('lets a plate from a home and a sale from a shop through', () => {
    expect(wrong(plate(), true)).toEqual([]);
    expect(wrong(sale(), false)).toEqual([]);
  });
  it('names everything that is missing at once', () => {
    expect(Object.keys(checkForm(emptyForm, true, null, NOW)).sort()).toEqual(
      ['address', 'category', 'location', 'title', 'window'].sort(),
    );
  });
  it('asks a home, and not a shop, when the food was cooked and where it waits', () => {
    expect(wrong(plate({ cookedAgo: null, address: emptyAddress }), true).sort()).toEqual([
      'address',
      'cookedAt',
    ]);
    expect(wrong(sale({ category: 'cooked', address: emptyAddress }), false)).toEqual([]);
  });
  it('wants a real reduction: ten percent or more', () => {
    expect(wrong(sale({ price: '72' }), false)).toEqual([]);
    expect(checkForm(sale({ price: '72.5' }), false, HERE, NOW).price).toEqual({
      key: 'invalid.discount',
      n: 10,
    });
    expect(wrong(sale({ price: '0' }), false)).toEqual(['price']);
    expect(discountOf(sale())).toBe(50);
  });
  it('limits quantities by who offers', () => {
    expect(checkForm(plate({ portions: 11 }), true, HERE, NOW).quantity).toMatchObject({ n: 10 });
    expect(wrong(sale({ quantity: '60000' }), false)).toEqual([]);
    expect(wrong(sale({ quantity: '60001' }), false)).toEqual(['quantity']);
  });
  it('never lets food out after its use-by date, counted on the day of the last pickup', () => {
    const day = { day: '30', month: '12', year: '2026' };
    expect(wrong(sale({ expiryClass: 'use_by', ...day }), false)).toEqual([]);
    // 22:30 UTC is already the 31st in Damascus.
    expect(wrong(sale({ expiryClass: 'use_by', ...day, end: '2026-12-30T22:30:00Z' }), false)).toEqual([
      'expiry',
    ]);
    // The same for "best before": what is offered to people is within its date (contract 15.1).
    expect(wrong(sale({ expiryClass: 'best_before', ...day, day: '1' }), false)).toEqual(['expiry']);
    expect(wrong(sale({ expiryClass: 'best_before', day: '31', month: '2', year: '2027' }), false)).toEqual([
      'expiry',
    ]);
  });
  it('wants the end after the start and after now', () => {
    expect(wrong(plate({ start: '2026-12-30T15:00:00Z' }), true)).toEqual(['window']);
    expect(wrong(plate({ end: '2026-12-30T10:00:00Z' }), true)).toEqual(['window']);
  });
});

describe('what is sent', () => {
  it('sends a home’s place and hold, and no price', () => {
    const sent = toListing(plate({ autoAccept: true, hold: '30' }), true, HERE, ['m-1'], NOW);
    expect(sent).toMatchObject({
      offer_type: 'free',
      quantity: 1,
      feeds_people: 1,
      hold_minutes: 30,
      lat: 33.5138,
      lng: 36.2985,
      auto_accept: true,
      media_ids: ['m-1'],
      cooked_at: '2026-12-30T08:09:00Z',
      pickup_start: '2026-12-30T10:10:00Z',
    });
    expect(sent.price).toBeUndefined();
  });
  it('never accepts by itself when the food waits at the door of a home', () => {
    expect(toListing(plate({ autoAccept: true, place: 'door' }), true, HERE, [], NOW).auto_accept).toBe(
      false,
    );
  });
  it('sends money as text with two decimals, from any keyboard', () => {
    const sent = toListing(sale(), false, null, [], NOW);
    expect([sent.original_price, sent.price, sent.quantity]).toEqual(['80.00', '40.00', 6]);
    expect(sent).not.toHaveProperty('lat');
  });
});

describe('help with the answers', () => {
  it('offers round clock times and keeps the one that was chosen', () => {
    const choices = endChoices(NOW, null, true);
    expect(choices[0]).toBe('2026-12-30T11:30:00Z');
    expect(choices.every((at) => /:(00|30):00Z$/.test(at))).toBe(true);
    expect(choices).toContain(usualEnd(NOW, null, true));
    expect(endChoices(NOW, null, true, '2026-12-30T11:00:00Z')[0]).toBe('2026-12-30T11:00:00Z');
  });
  it('asks once about a price that looks like old pounds', () => {
    expect(oldPoundsGuess(sale({ originalPrice: '8000' }), 'bakery', 500)).toBe(80);
    expect(oldPoundsGuess(sale({ originalPrice: '500' }), 'bakery', 500)).toBeNull();
    // A wholesaler sells whole pallets.
    expect(oldPoundsGuess(sale({ originalPrice: '8000' }), 'factory', 500)).toBeNull();
  });
  it('brings a draft back without times that have passed, and nothing from a broken one', () => {
    const saved = JSON.stringify({ ...plate(), start: '2026-12-29T10:00:00Z', end: '2026-12-29T14:00:00Z' });
    expect(parseDraft(saved, NOW)).toMatchObject({ title: 'مجدّرة', start: null, end: null });
    expect(parseDraft('{"title": 5}', NOW)).toBeNull();
    expect(parseDraft('{broken', NOW)).toBeNull();
    expect(parseDraft(null, NOW)).toBeNull();
  });
});

describe('the address of a home', () => {
  const door = { street: 'شارع بغداد', building: '12', floor: '3', landmark: 'جنب الجامع', quarter: '' };
  it('goes in parts, without building and floor when one meets at a landmark', () => {
    const sent = (place: OfferForm['place']) =>
      toListing(plate({ place, address: door }), true, HERE, [], NOW).address;
    expect(sent('door')).toEqual({ ...door, quarter: null });
    expect(sent('landmark')).toEqual({ ...door, quarter: null, building: null, floor: null });
  });
  it('is never sent for a shop', () => {
    expect(toListing(sale({ address: door }), false, HERE, [], NOW)).not.toHaveProperty('address');
  });
  it('holds no phone number', () => {
    const address = { ...emptyAddress, landmark: 'اتصل ٠٩٣٣١٢٣٤٥٦' };
    expect(checkForm(plate({ address }), true, HERE, NOW).address).toEqual({ key: 'invalid.addressNumber' });
  });
  it('is kept from a draft that had it in one line', () => {
    const saved = JSON.stringify({ title: 'مجدّرة', address: 'قدام الصيدلية' });
    expect(parseDraft(saved, NOW)?.address).toEqual({ ...emptyAddress, landmark: 'قدام الصيدلية' });
  });
});
