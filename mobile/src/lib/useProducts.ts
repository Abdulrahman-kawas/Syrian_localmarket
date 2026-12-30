import { useQuery } from '@tanstack/react-query';
import { api } from '@/api/endpoints';
import type { Product } from '@/api/types';
import { foldWords, matchesWords } from './fold';
import { useSettled } from './useSettled';

const MOST = 50;
const SHOWN = 4;
const FRESH_MS = 5 * 60_000;

/** Fixed products that fit what is typed: names that begin with it first. Pure, so that it works on any list. */
export function suggestProducts(
  typed: string,
  lists: readonly (readonly Product[] | undefined)[],
): Product[] {
  const start = foldWords(typed).join(' ');
  if (!start) return [];
  const seen = new Set<string>();
  const fits = lists
    .flatMap((list) => list ?? [])
    .filter((product) => {
      if (seen.has(product.id)) return false;
      seen.add(product.id);
      return matchesWords(`${product.name_ar} ${product.name_en}`, typed);
    });
  const begins = (product: Product) =>
    [product.name_ar, product.name_en].some((name) => foldWords(name).join(' ').startsWith(start));
  return [...fits.filter(begins), ...fits.filter((product) => !begins(product))].slice(0, SHOWN);
}

/**
 * Suggestions while somebody types. The most used products are kept on the phone and answer at once, also without
 * a network; the server adds rarer ones a moment later.
 */
export function useProducts(typed: string, on: boolean): Product[] {
  const q = useSettled(typed.trim());
  const usual = useQuery({
    queryKey: ['products'],
    queryFn: ({ signal }) => api.products(undefined, MOST, signal),
    staleTime: FRESH_MS,
    meta: { keep: true },
  });
  const found = useQuery({
    queryKey: ['products', q],
    queryFn: ({ signal }) => api.products(q, 8, signal),
    enabled: on && q.length >= 2,
    staleTime: FRESH_MS,
    gcTime: FRESH_MS,
  });
  return on ? suggestProducts(typed, [found.data, usual.data]) : [];
}
