import { shownNumber, SILENCE_SECONDS, type Told } from './showNumber';

const STEP = 1000;
const T = STEP * 60;
/** An answer at second 20 of step 1000 that names the number of that step. */
const told = (over: Partial<Told> = {}): Told => ({
  showStep: STEP,
  changesAt: T + 60,
  answeredAt: T + 20,
  ...over,
});

describe('the number on the receiver’s screen', () => {
  it('counts alone before the server has said anything', () => {
    expect(shownNumber(null, T + 5)).toEqual({ step: STEP, changesAt: T + 60, offline: true });
  });

  it('shows the number the server named, also after its minute, while answers arrive', () => {
    const now = T + 61;
    expect(shownNumber(told({ answeredAt: now - 2 }), now)).toMatchObject({ step: STEP, offline: false });
  });

  it('goes on alone after thirty seconds of silence', () => {
    const answer = told();
    expect(shownNumber(answer, answer.answeredAt + SILENCE_SECONDS).offline).toBe(false);
    expect(shownNumber(answer, answer.answeredAt + SILENCE_SECONDS + 1)).toMatchObject({
      step: STEP,
      offline: true,
    });
    expect(shownNumber(answer, T + 65)).toEqual({ step: STEP + 1, changesAt: T + 120, offline: true });
  });

  it('keeps a number the giver may be looking at until its time is up, then never shows it again', () => {
    // Pinned for the tiles at second 50, so it lasts past its own minute.
    const pinned = told({ changesAt: T + 110, answeredAt: T + 50 });
    expect(shownNumber(pinned, T + 100)).toEqual({ step: STEP, changesAt: T + 110, offline: true });
    expect(shownNumber(pinned, T + 111).step).toBe(STEP + 1);
  });

  it('moves past a pinned number even when the clock is still inside its minute', () => {
    const pinned = told({ showStep: STEP, changesAt: T + 40, answeredAt: T });
    expect(shownNumber(pinned, T + 41).step).toBe(STEP + 1);
  });
});
