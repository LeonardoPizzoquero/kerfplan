import { describe, expect, it } from 'vitest';

import type { SolveRequest } from '../order';
import { solve } from './solve';

const request = (overrides: Partial<SolveRequest>): SolveRequest => ({
  stocks: [{ length: 6000, qty: null }],
  pieces: [],
  kerf: 0,
  minLeftover: 0,
  ...overrides,
});

describe('solve', () => {
  it('compares with FFD when there is one unlimited bar size', () => {
    const reply = solve({
      id: 7,
      request: request({
        pieces: [
          { length: 2300, qty: 6 },
          { length: 1200, qty: 10 },
          { length: 850, qty: 25 },
          { length: 430, qty: 40 },
        ],
        kerf: 3,
      }),
    });
    expect(reply.id).toBe(7);
    if (!reply.ok) throw new Error('expected a plan');
    const bars = reply.plan.patterns.reduce((n, p) => n + p.count, 0);
    expect(reply.ffdBars).toBeGreaterThanOrEqual(bars);
    expect(bars).toBeGreaterThanOrEqual(reply.plan.lowerBound ?? 0);
  });

  it('skips the comparison with limited stock', () => {
    const reply = solve({
      id: 1,
      request: request({
        stocks: [
          { length: 6000, qty: null },
          { length: 2400, qty: 2 },
        ],
        pieces: [{ length: 1000, qty: 4 }],
      }),
    });
    expect(reply).toMatchObject({ ok: true, ffdBars: null });
  });

  it('returns order problems as codes the page can translate', () => {
    expect(
      solve({
        id: 2,
        request: request({ stocks: [{ length: 1000, qty: null }], pieces: [{ length: 1200, qty: 1, label: 'X' }] }),
      }),
    ).toEqual({ id: 2, ok: false, code: 'pieceTooLong', params: { name: 'X', length: 1200, bar: 1000 } });
    expect(
      solve({
        id: 3,
        request: request({ stocks: [{ length: 1000, qty: 1 }], pieces: [{ length: 600, qty: 2 }] }),
      }),
    ).toMatchObject({ ok: false, code: 'stockRanOut' });
  });
});
