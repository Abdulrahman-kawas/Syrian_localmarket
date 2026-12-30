import { createI18n } from '@/i18n';
import {
  addressForm,
  addressText,
  emptyAddress,
  fillFrom,
  findable,
  holdsNumber,
  placeText,
  sameName,
  toAddress,
} from './address';

const ar = createI18n('ar', 'latn');
const en = createI18n('en', 'latn');
const full = {
  street: 'شارع بغداد',
  building: '12',
  floor: '3',
  landmark: 'جنب جامع النور',
  quarter: 'الصالحية',
};

describe('an address in parts', () => {
  it('reads in the order in which one looks for it, with a word before bare numbers', () => {
    expect(addressText(full, null, ar)).toBe('شارع بغداد، بناء 12، طابق 3، جنب جامع النور، الصالحية');
    expect(addressText({ ...full, building: 'بناء الزهور', floor: 'الأرضي' }, null, ar)).toBe(
      'شارع بغداد، بناء الزهور، الأرضي، جنب جامع النور، الصالحية',
    );
    expect(addressText({ ...full, building: '12/أ' }, null, en)).toContain('12/أ');
  });
  it('names the quarter once when the area is the same', () => {
    const at = (quarter: string) =>
      placeText(
        {
          address: { ...toAddress(emptyAddress), street: 'شارع بغداد', quarter },
          address_note: null,
          area: { name_ar: 'المزة', name_en: 'Mezzeh' },
        },
        ar,
      );
    expect(at('المزة')).toBe('شارع بغداد، المزة');
    expect(at('فيلات غربية')).toBe('شارع بغداد، فيلات غربية، المزة');
  });
  it('leaves out what nobody typed, and shows the old line where there are no parts', () => {
    expect(addressText({ ...toAddress(emptyAddress), landmark: 'قدام الصيدلية' }, 'x', ar)).toBe(
      'قدام الصيدلية',
    );
    expect(addressText(null, 'خلف البلدية', ar)).toBe('خلف البلدية');
    expect(addressText(null, null, ar)).toBe('');
  });
  it('sends trimmed parts, and nothing for an empty one', () => {
    expect(toAddress({ ...emptyAddress, street: ' شارع بغداد ', floor: '  ' })).toEqual({
      street: 'شارع بغداد',
      quarter: null,
      building: null,
      floor: null,
      landmark: null,
    });
  });
  it('takes an old single line for the landmark', () => {
    expect(addressForm(null, 'جنب الفرن').landmark).toBe('جنب الفرن');
    expect(addressForm({ ...full, landmark: null }, 'شارع بغداد، بناء 12').landmark).toBe('');
  });
  it('needs a street or a landmark', () => {
    expect(findable({ ...emptyAddress, quarter: 'المزة', building: '4' })).toBe(false);
    expect(findable({ ...emptyAddress, landmark: 'جنب الجامع' })).toBe(true);
    expect(findable({ ...emptyAddress, street: 'شارع النصر' })).toBe(true);
  });
  it('refuses a phone number in any digits, not a house number', () => {
    expect(holdsNumber('اتصل 0933123456')).toBe(true);
    expect(holdsNumber('٠٩٣٣١٢٣٤٥٦')).toBe(true);
    expect(holdsNumber('بناء 1204')).toBe(false);
  });
});

describe('names taken from the map', () => {
  const found = { street: 'شارع بغداد', quarter: 'الصالحية' };
  it('fill the form', () => {
    expect(fillFrom(emptyAddress, found, null)).toMatchObject(found);
  });
  it('leave typed words alone where the map knows nothing', () => {
    const typed = { ...emptyAddress, street: 'نزلة الجسر', quarter: 'المزة', building: '4' };
    expect(fillFrom(typed, { street: null, quarter: null }, null)).toEqual(typed);
  });
  it('go again when the pin moved to a place without names', () => {
    const filled = fillFrom({ ...emptyAddress, landmark: 'جنب الجامع' }, found, null);
    expect(fillFrom(filled, { street: null, quarter: null }, found)).toEqual({
      ...emptyAddress,
      landmark: 'جنب الجامع',
    });
  });
});

describe('two names for one shop', () => {
  it.each([
    ['فرن الشهباء', 'مخبز الشهباء'],
    ['حلويات أبو علي', 'أبو علي للحلويات'],
    ['Al-Noor Bakery', 'al noor'],
    ['فرن', 'فرن'],
  ])('%s = %s', (one, other) => expect(sameName(one, other)).toBe(true));
  it.each([
    ['فرن الشهباء', 'فرن النوفرة'],
    ['مطعم', 'فرن الشام'],
    ['', 'فرن الشام'],
  ])('%s is not %s', (one, other) => expect(sameName(one, other)).toBe(false));
});
