import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it } from 'vitest';
import type { Carrier } from '../api/types';
import { en } from '../i18n/en';
import { CONFIG, open, serve } from '../test/server';

const company: Carrier = {
  id: 'k-1',
  name_ar: 'شركة التجربة',
  name_en: 'Example Shipping',
  phone: '+963112223344',
  governorates: ['SY-DI', 'SY-HL'],
  days: 3,
  to_door: true,
  collects: true,
  cold: false,
  fee_same: '15.00',
  fee_other: null,
  is_on: true,
  offers: 4,
  on_the_way: 2,
};

it('lists the companies and says that shipping is still locked', async () => {
  serve({ 'GET /config': CONFIG, 'GET /admin/carriers': { body: { open: false, items: [company] } } });
  open('/carriers');
  const table = await screen.findByRole('table', { name: en['nav.carriers'] });
  const [, row] = within(table).getAllByRole('row');
  expect(row.textContent).toContain('Example Shipping');
  expect(row.textContent).toContain('Damascus, Aleppo');
  expect(row.textContent).toContain(en['carriers.collects']);
  expect(row.textContent).not.toContain(en['carriers.cold']);
  expect(screen.getByText(en['carriers.locked'])).toBeTruthy();
});

it('adds a company, and keeps the rest when one is changed', async () => {
  const server = serve({
    'GET /config': CONFIG,
    'GET /admin/carriers': { body: { open: true, items: [company] } },
    'POST /admin/carriers': { status: 201, body: company },
    'PATCH /admin/carriers/k-1': { body: { ...company, is_on: false } },
  });
  open('/carriers');
  await userEvent.click(await screen.findByRole('button', { name: en['carriers.add'] }));
  await userEvent.type(screen.getByLabelText(en['names.ar']), 'شركة');
  await userEvent.type(screen.getByLabelText(en['names.en']), 'Another');
  await userEvent.click(screen.getByLabelText(en['carriers.cold']));
  await userEvent.click(screen.getByLabelText('Aleppo'));
  await userEvent.click(screen.getByRole('button', { name: en['common.save'] }));
  await screen.findByRole('button', { name: en['carriers.add'] });
  const sent = server.to('POST', '/admin/carriers')[0].body as Carrier;
  expect(sent).toMatchObject({
    name_en: 'Another',
    phone: null,
    cold: true,
    collects: false,
    fee_same: null,
  });
  expect(sent.governorates).toHaveLength(13);

  await userEvent.click(screen.getByRole('button', { name: 'Edit Example Shipping' }));
  await userEvent.click(screen.getByLabelText(en['carriers.is_on']));
  await userEvent.click(screen.getByRole('button', { name: en['common.save'] }));
  await screen.findByRole('button', { name: en['carriers.add'] });
  const patched = server.to('PATCH', '/admin/carriers/k-1')[0].body as Carrier;
  expect(patched).toMatchObject({ is_on: false, collects: true, days: 3, governorates: ['SY-DI', 'SY-HL'] });
});
