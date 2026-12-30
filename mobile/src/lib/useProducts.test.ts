import type { Product } from '@/api/types';
import { foldWords, matchesWords } from './fold';
import { emptyForm, takeProduct } from './offerForm';
import { suggestProducts } from './useProducts';

const product = (id: string, name_ar: string, name_en: string, over: Partial<Product> = {}): Product => ({
  id,
  name_ar,
  name_en,
  category: 'bread',
  unit_label: null,
  ...over,
});
const saj = product('saj', 'خبز صاج', 'Saj bread', { unit_label: 'ربطة' });
const arabic = product('arabic', 'خبز عربي', 'Arabic bread');
const labneh = product('labneh', 'لبنة بلدية', 'Labneh', { category: 'dairy_eggs' });
const kunafa = product('kunafa', 'كنافة بجبنة', 'Kunafa with cheese', { category: 'sweets' });
const names = (typed: string, ...lists: Product[][]) => suggestProducts(typed, lists).map(({ id }) => id);

describe('Arabic words made equal', () => {
  it('ignores marks, forms of alef, yeh and teh marbuta, and the article', () => {
    expect(foldWords('الخُبزُ العربيّ')).toEqual(foldWords('خبز عربى'));
    expect(foldWords('لبنة')).toEqual(foldWords('لبنه'));
    expect(foldWords('أرزّ ٥ كيلو')).toEqual(['ارز', '5', 'كيلو']);
  });
  it('keeps short words that only look like the article', () => {
    expect(foldWords('الو')).toEqual(['الو']);
  });
  it('wants every typed word, in any order, from its beginning', () => {
    expect(matchesWords('خبز صاج', 'صاج خبز')).toBe(true);
    expect(matchesWords('خبز صاج', 'صا')).toBe(true);
    expect(matchesWords('خبز صاج', 'اج')).toBe(false);
    expect(matchesWords('خبز صاج', 'خبز عربي')).toBe(false);
    expect(matchesWords('خبز صاج', ' ')).toBe(false);
  });
});

describe('ready names while typing', () => {
  const usual = [kunafa, saj, arabic, labneh];
  it('answers from the first letter, from the list on the phone alone', () => {
    expect(names('ل', usual)).toEqual(['labneh']);
    expect(names('خبز', usual)).toEqual(['saj', 'arabic']);
    expect(names('bread', usual)).toEqual(['saj', 'arabic']);
  });
  it('puts names that begin with the typed words first', () => {
    const cheese = product('cheese', 'جبنة عكاوي', 'Akkawi cheese');
    expect(names('جبنة', [kunafa, cheese])).toEqual(['cheese']);
    expect(names('cheese', [kunafa, product('c', 'جبنة', 'Cheese')])).toEqual(['c', 'kunafa']);
  });
  it('shows each once and four at most', () => {
    expect(names('خبز', [saj], usual)).toEqual(['saj', 'arabic']);
    const many = Array.from({ length: 9 }, (_, n) => product(`p${n}`, `خبز ${n}`, `Bread ${n}`));
    expect(names('خبز', many)).toHaveLength(4);
  });
  it('is quiet while nothing is typed or nothing fits', () => {
    expect(names('', usual)).toEqual([]);
    expect(names('صابون', usual)).toEqual([]);
  });
  it('fills in the name in the reader’s language, the kind and the unit', () => {
    expect(takeProduct(saj, 'ar')).toEqual({
      productId: 'saj',
      title: 'خبز صاج',
      category: 'bread',
      unit: 'ربطة',
    });
    expect({ ...emptyForm, unit: 'كيلو', ...takeProduct(arabic, 'en') }).toMatchObject({
      title: 'Arabic bread',
      unit: 'كيلو',
    });
  });
});
