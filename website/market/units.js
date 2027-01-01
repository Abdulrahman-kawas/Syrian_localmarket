// What one of it is: a kilo, a litre, a bundle, or whatever the giver types. The server keeps the Arabic word; here it is counted and translated.
import { t, lang } from './ui.js';

// The word that is stored: one, two, three to ten, and more, in Arabic; one and more in English.
const UNITS = {
  'حصة': [['حصة', 'حصتين', 'حصص', 'حصة'], ['portion', 'portions']], 'كيلو': [['كيلو', '2 كيلو', 'كيلو', 'كيلو'], ['kilo', 'kilos']], 'نص كيلو': [['نص كيلو', '2 × نص كيلو', '× نص كيلو', '× نص كيلو'], ['half kilo', 'half kilos']], 'ليتر': [['ليتر', '2 ليتر', 'ليتر', 'ليتر'], ['litre', 'litres']],
  'ربطة': [['ربطة', 'ربطتين', 'ربطات', 'ربطة'], ['bundle', 'bundles']], 'كيس': [['كيس', 'كيسين', 'أكياس', 'كيس'], ['bag', 'bags']], 'علبة': [['علبة', 'علبتين', 'علب', 'علبة'], ['tub', 'tubs']], 'صندوق': [['صندوق', 'صندوقين', 'صناديق', 'صندوق'], ['box', 'boxes']], 'قطعة': [['قطعة', 'قطعتين', 'قطع', 'قطعة'], ['piece', 'pieces']],
  'وجبة': [['وجبة', 'وجبتين', 'وجبات', 'وجبة'], ['meal', 'meals']], 'صينية': [['صينية', 'صينيتين', 'صواني', 'صينية'], ['tray', 'trays']], 'سندويشة': [['سندويشة', 'سندويشتين', 'سندويشات', 'سندويشة'], ['sandwich', 'sandwiches']], 'رغيف': [['رغيف', 'رغيفين', 'أرغفة', 'رغيف'], ['loaf', 'loaves']], 'باقة': [['باقة', 'باقتين', 'باقات', 'باقة'], ['bunch', 'bunches']], 'دزينة': [['دزينة', 'دزينتين', 'دزينات', 'دزينة'], ['dozen', 'dozen']],
};
export const NAMES = Object.keys(UNITS);
/** What people usually count this kind of food in, until the giver says otherwise. */
export const USUAL = { bread: 'ربطة', vegetables: 'كيلو', cooked: 'حصة', sweets: 'كيلو', dairy_eggs: 'كيلو', meat: 'كيلو', packaged: 'قطعة' };

/** One of it: "كيلو", "kilo". What the giver typed stays as it is. */
export const unit = (u) => UNITS[u]?.[lang === 'ar' ? 0 : 1][0] ?? u;
/** "3 أكياس", "2 kilos". Without a unit only the number. */
export function amount(n, u) {
  const count = Number(n).toLocaleString('en-US'); if (!u) return count; const forms = UNITS[u]; if (!forms) return `${count} × \u2068${u}\u2069`;
  if (lang !== 'ar') return `${count} ${forms[1][n === 1 ? 0 : 1]}`; if (n === 2) return forms[0][1]; const rest = n % 100; return `${count} ${forms[0][n === 1 ? 0 : rest >= 3 && rest <= 10 ? 2 : 3]}`;
}
/** Only the word, beside a number that is typed. */
export const word = (n, u) => u ? n === 2 ? unit(u) : amount(n, u).replace(/^[\d,]+ (× )?/, '') : '';
/** What was typed, also with Arabic digits. */
export const digits = (v) => Number(String(v).replace(/[٠-٩]/g, (d) => d.charCodeAt(0) - 1632).replace(/[^\d.]/g, '')) || 0;
/** Beside a title, only when there is more to say than "one". */
export const howMuch = (n, u) => n > 1 || (u && u !== 'حصة') ? amount(n, u) : '';
/** Under a price: what it is the price of. */
export const per = (u) => u && u !== 'حصة' && u !== 'قطعة' ? t('per', { u: unit(u) }) : '';
