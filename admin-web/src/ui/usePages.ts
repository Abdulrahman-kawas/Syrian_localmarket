import { useInfiniteQuery } from '@tanstack/react-query';
import type { Query } from '../api/client';
import type { Page } from '../api/types';

/** A list that grows with "show more". */
export function usePages<T>(name: string, load: (query: Query) => Promise<Page<T>>, filters: Query = {}) {
  const query = useInfiniteQuery({
    queryKey: [name, filters],
    queryFn: ({ pageParam }) => load({ ...filters, cursor: pageParam }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  });
  return { ...query, rows: query.data?.pages.flatMap((page) => page.items) ?? [] };
}
