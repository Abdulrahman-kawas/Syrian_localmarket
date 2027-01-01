import { governorates } from '@/theme/governorates';
import { CITY, governorateAt, SYRIA } from './syria';
import { outlines } from './syria.gen';

describe('the map of the governorates', () => {
  it('has all fourteen, inside its drawing', () => {
    expect(Object.keys(outlines).sort()).toEqual(governorates.map(({ code }) => code).sort());
    for (const { at, path } of Object.values(outlines)) {
      expect(path).toMatch(/^M\d/);
      expect(at[0] > 0 && at[0] < SYRIA.width && at[1] > 0 && at[1] < SYRIA.height).toBe(true);
    }
  });
  it('knows each one by a press on its number', () => {
    for (const { code } of governorates)
      expect([code, governorateAt(outlines[code].at)]).toEqual([code, code]);
  });
  it('gives Damascus more room than it has, and the sea to the nearest coast', () => {
    const [x, y] = outlines[CITY].at;
    expect(governorateAt([x + 30, y + 30])).toBe(CITY);
    expect(governorateAt([0, 320])).toBe('SY-LA');
  });
});
