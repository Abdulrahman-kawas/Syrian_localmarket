import { ApiError } from './client';
import { orElse, withNote } from './older';
import type { ProviderInput } from './types';

describe('a server without section 19', () => {
  it('gets the address as one line too, in the order in which one looks', () => {
    const address = {
      street: 'شارع بغداد',
      building: '12',
      floor: null,
      landmark: 'جنب الجامع',
      quarter: null,
    };
    expect(withNote({ name: 'x', address })).toEqual({
      name: 'x',
      address,
      address_note: 'شارع بغداد، 12، جنب الجامع',
    });
  });
  it('keeps the address it has when only something else is changed', () => {
    const patch: Partial<ProviderInput> = { name: 'x' };
    expect(withNote(patch)).toEqual({ name: 'x' });
  });
  it('answers for a missing route, and for nothing but that', async () => {
    const instead = orElse(() => 'nothing');
    await expect(instead(new ApiError(404, 'NOT_FOUND', ''))).resolves.toBe('nothing');
    await expect(instead(new ApiError(429, 'RATE_LIMITED', ''))).rejects.toMatchObject({ status: 429 });
  });
});
