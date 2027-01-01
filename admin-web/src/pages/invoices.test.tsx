import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it } from 'vitest';
import type { Invoice } from '../api/types';
import { en } from '../i18n/en';
import { CONFIG, open, serve } from '../test/server';

const sheet = (over: Partial<Invoice> = {}): Invoice => ({
  id: 'i-1',
  document: 'invoice',
  number: '000012',
  claim_id: 'c-1',
  paid_id: null,
  seller: { id: 'p-1', kind: 'bakery', name: 'فرن القلعة' },
  buyer_name: 'هدى',
  title: 'خبز',
  total: '1285.00',
  issued_at: '2026-12-30T11:20:00Z',
  voided_at: null,
  void_reason: null,
  code: 'ABCDEFGH23456789',
  pulls_count: 1,
  pulls: [{ side: 'buyer', name: 'هدى', lang: 'ar', at: '2026-12-30T12:00:00Z' }],
  ...over,
});

it('lists the sheets, who took them out, and finds one by its code', async () => {
  const gone = sheet({
    id: 'i-2',
    number: '000013',
    claim_id: null,
    paid_id: 'f-1',
    voided_at: '2026-12-31T08:00:00Z',
    void_reason: 'returned',
    pulls_count: 0,
    pulls: [],
  });
  const server = serve({
    'GET /config': CONFIG,
    'GET /admin/invoices': { body: { items: [sheet(), gone], next_cursor: null, has_more: false } },
  });
  open('/invoices');
  const table = await screen.findByRole('table', { name: en['nav.invoices'] });
  const [, first, second] = within(table).getAllByRole('row');
  expect(first.textContent).toContain('000012');
  expect(first.textContent).toContain('1,285');
  expect(first.textContent).toContain('30/12/2026, 15:00 · ar');
  expect(within(first).getByRole('link', { name: 'خبز' }).getAttribute('href')).toBe('/trace/claim/c-1');
  expect(within(first).getByRole('link', { name: 'فرن القلعة' }).getAttribute('href')).toBe('/providers/p-1');
  expect(second.textContent).toContain(en['void.returned']);
  expect(second.textContent).toContain(en['invoices.paid']);
  await userEvent.type(screen.getByRole('searchbox', { name: en['common.filter'] }), 'ABCDEFGH23456789');
  await userEvent.click(screen.getByRole('button', { name: en['common.apply'] }));
  await screen.findByRole('table', { name: en['nav.invoices'] });
  expect(server.to('GET', '/admin/invoices').at(-1)?.query.q).toBe('ABCDEFGH23456789');
});
