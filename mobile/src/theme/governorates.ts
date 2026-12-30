/** ISO 3166-2:SY codes, the same ones the API uses. */
export type GovernorateCode =
  | 'SY-DI'
  | 'SY-RD'
  | 'SY-HL'
  | 'SY-HI'
  | 'SY-HM'
  | 'SY-LA'
  | 'SY-TA'
  | 'SY-ID'
  | 'SY-RA'
  | 'SY-DY'
  | 'SY-HA'
  | 'SY-DR'
  | 'SY-SU'
  | 'SY-QU';

export interface Bilingual {
  ar: string;
  en: string;
}

/** What a governorate is. How it is painted is a matter of the look: `tint` in `looks/<name>/tokens.ts`. */
export interface Governorate {
  code: GovernorateCode;
  name: Bilingual;
  /** Bundled image ids, as returned by require(). */
  motif: number;
  craft: Bilingual;
  dish: Bilingual;
  dishImage: number;
}

export const governorates: readonly Governorate[] = [
  {
    code: 'SY-DI',
    name: { ar: 'دمشق', en: 'Damascus' },
    motif: require('../../assets/motifs/damascus.png'),
    craft: { ar: 'نسيج الدامسكو', en: 'Damask weave' },
    dish: { ar: 'فتّة وتسقية', en: 'Fatteh' },
    dishImage: require('../../assets/food/dish_damascus.webp'),
  },
  {
    code: 'SY-RD',
    name: { ar: 'ريف دمشق', en: 'Rif Dimashq' },
    motif: require('../../assets/motifs/rif_dimashq.png'),
    craft: { ar: 'زهر المشمش والورد', en: 'Apricot blossom and rose' },
    dish: { ar: 'مشمش وقمر الدين', en: 'Apricots' },
    dishImage: require('../../assets/food/dish_rif_dimashq.webp'),
  },
  {
    code: 'SY-HL',
    name: { ar: 'حلب', en: 'Aleppo' },
    motif: require('../../assets/motifs/aleppo.png'),
    craft: { ar: 'صابون الغار المرصوص', en: 'Stacked laurel soap' },
    dish: { ar: 'كباب بالكرز', en: 'Cherry kebab' },
    dishImage: require('../../assets/food/dish_aleppo.webp'),
  },
  {
    code: 'SY-HI',
    name: { ar: 'حمص', en: 'Homs' },
    motif: require('../../assets/motifs/homs.png'),
    craft: { ar: 'شارع الأعمدة بتدمر', en: "Palmyra's colonnade" },
    dish: { ar: 'حلاوة حمصية', en: 'Homsi halawa' },
    dishImage: require('../../assets/food/dish_homs.webp'),
  },
  {
    code: 'SY-HM',
    name: { ar: 'حماة', en: 'Hama' },
    motif: require('../../assets/motifs/hama.png'),
    craft: { ar: 'الناعورة', en: 'The noria' },
    dish: { ar: 'باطرش', en: 'Batersh' },
    dishImage: require('../../assets/food/dish_hama.webp'),
  },
  {
    code: 'SY-LA',
    name: { ar: 'اللاذقية', en: 'Latakia' },
    motif: require('../../assets/motifs/latakia.png'),
    craft: { ar: 'مسمارية أوغاريت', en: 'Ugaritic script' },
    dish: { ar: 'سمكة حرّة', en: 'Samke harra' },
    dishImage: require('../../assets/food/dish_latakia.webp'),
  },
  {
    code: 'SY-TA',
    name: { ar: 'طرطوس', en: 'Tartus' },
    motif: require('../../assets/motifs/tartus.png'),
    craft: { ar: 'مراكب أرواد', en: 'Arwad boats' },
    dish: { ar: 'صيّادية', en: 'Sayadieh' },
    dishImage: require('../../assets/food/dish_tartus.webp'),
  },
  {
    code: 'SY-ID',
    name: { ar: 'إدلب', en: 'Idlib' },
    motif: require('../../assets/motifs/idlib.png'),
    craft: { ar: 'غصن الزيتون', en: 'Olive branch' },
    dish: { ar: 'شعيبيات أريحا', en: 'Ariha shaabiyat' },
    dishImage: require('../../assets/food/dish_idlib.webp'),
  },
  {
    code: 'SY-RA',
    name: { ar: 'الرقة', en: 'Raqqa' },
    motif: require('../../assets/motifs/raqqa.png'),
    craft: { ar: 'خزف الرقة', en: 'Raqqa ware' },
    dish: { ar: 'سياييل', en: 'Siyayil' },
    dishImage: require('../../assets/food/dish_raqqa.webp'),
  },
  {
    code: 'SY-DY',
    name: { ar: 'دير الزور', en: 'Deir ez-Zor' },
    motif: require('../../assets/motifs/deir_ez_zor.png'),
    craft: { ar: 'الجسر المعلّق', en: 'The suspension bridge' },
    dish: { ar: 'بامية ديرية', en: 'Deiri okra' },
    dishImage: require('../../assets/food/dish_deir_ez_zor.webp'),
  },
  {
    code: 'SY-HA',
    name: { ar: 'الحسكة', en: 'Hasakah' },
    motif: require('../../assets/motifs/hasakah.png'),
    craft: { ar: 'سنابل الجزيرة', en: 'Jazira wheat' },
    dish: { ar: 'كليجة', en: 'Kleicha' },
    dishImage: require('../../assets/food/dish_hasakah.webp'),
  },
  {
    code: 'SY-DR',
    name: { ar: 'درعا', en: 'Daraa' },
    motif: require('../../assets/motifs/daraa.png'),
    craft: { ar: 'مدرّج بصرى', en: 'Bosra theatre' },
    dish: { ar: 'مليحي', en: 'Mleihi' },
    dishImage: require('../../assets/food/dish_daraa.webp'),
  },
  {
    code: 'SY-SU',
    name: { ar: 'السويداء', en: 'As-Suwayda' },
    motif: require('../../assets/motifs/suwayda.png'),
    craft: { ar: 'أطباق القش', en: 'Straw trays' },
    dish: { ar: 'لزّاقيات', en: 'Lazzaqiyat' },
    dishImage: require('../../assets/food/dish_suwayda.webp'),
  },
  {
    code: 'SY-QU',
    name: { ar: 'القنيطرة', en: 'Quneitra' },
    motif: require('../../assets/motifs/quneitra.png'),
    craft: { ar: 'النفل والنحل', en: 'Clover and honeycomb' },
    dish: { ar: 'عسل النفل', en: 'Clover honey' },
    dishImage: require('../../assets/food/dish_quneitra.webp'),
  },
];

const byCode = new Map(governorates.map((g) => [g.code, g]));

export const isGovernorateCode = (value: unknown): value is GovernorateCode =>
  byCode.has(value as GovernorateCode);

/** Unknown codes fall back to Damascus so a new server value can never crash a screen. */
export const governorate = (code: string | null | undefined): Governorate =>
  byCode.get(code as GovernorateCode) ?? governorates[0];
