import type { Card, Category } from '@/api/types';

/** Invented offers for the component gallery. Not loaded by any real screen. */
export const GALLERY_NOW = new Date('2026-12-27T15:10:00Z');

const card = (id: number, title: string, category: Category, extra: Partial<Card>): Card => ({
  id: `00000000-0000-4000-8000-00000000000${id}`,
  product_id: null,
  offer_type: 'sale',
  status: 'active',
  title,
  category,
  image: null,
  provider: { id: `shop-${id}`, name: 'فرن الأمل', kind: 'bakery', verified: true, deals: 128 },
  area: { name_ar: 'الجميلية', name_en: 'Al-Jamiliyah' },
  governorate: 'SY-HL',
  price: '40.00',
  original_price: '80.00',
  discount_percent: 50,
  currency: 'SYP',
  unit_label: null,
  quantity_available: 6,
  quantity_total: 12,
  feeds_people: null,
  expiry_date: null,
  expiry_class: null,
  pickup_start: '2026-12-27T09:00:00Z',
  pickup_end: '2026-12-27T18:00:00Z',
  distance_m: 280,
  location_exact: true,
  within_radius: true,
  paid_forward: false,
  ...extra,
});

export const galleryOffers: readonly Card[] = [
  card(1, 'خبز تنّور، ربطة', 'bread', {}),
  card(2, 'مجدّرة، صحن كبير', 'cooked', {
    offer_type: 'free',
    provider: { id: 'home', name: null, kind: 'individual', verified: false, deals: 3 },
    price: null,
    original_price: null,
    discount_percent: null,
    distance_m: 500,
    location_exact: false,
    pickup_start: '2026-12-27T13:00:00Z',
    pickup_end: '2026-12-27T16:00:00Z',
  }),
  card(3, 'لبنة بلدية بزيت زيتون من عفرين، مرطبان كيلو', 'dairy_eggs', {
    provider: { id: 'shop-3', name: 'بقالية أبو علي وأولاده', kind: 'grocery', verified: false, deals: 0 },
    price: '1250.00',
    original_price: '2500.00',
    expiry_date: '2027-01-03',
    expiry_class: 'use_by',
    distance_m: 1240,
    pickup_end: '2026-12-28T09:00:00Z',
  }),
];

/** One number per first digit, in a scrambled order. */
export const galleryCodes = ['4821', '2067', '7350', '9148', '3694', '5932', '1576', '8405', '6213'];
