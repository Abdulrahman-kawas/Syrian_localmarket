import type { ar } from './ar';

export type PluralForm = 'one' | 'two' | 'few' | 'many' | 'other';
export type Plural = Partial<Record<PluralForm, string>> & { other: string };

type Source = typeof ar;
/** Every language must have exactly the Arabic keys; plural entries must stay plural. */
export type Strings = { [K in keyof Source]: Source[K] extends string ? string : Plural };
export type StringKey = { [K in keyof Source]: Source[K] extends string ? K : never }[keyof Source];
export type PluralKey = Exclude<keyof Source, StringKey>;
