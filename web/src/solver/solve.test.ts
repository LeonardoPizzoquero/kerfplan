import { describe, expect, it } from 'vitest';

import type { SheetsRequest, SolveRequest } from '../order';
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
    if (!reply.ok || reply.kind !== 'bars') throw new Error('expected a plan');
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

describe('solve with sheets', () => {
  const sheets = (overrides: Partial<SheetsRequest>): SheetsRequest => ({
    kind: 'sheets',
    sheetWidth: 2440,
    sheetHeight: 1220,
    panels: [],
    kerf: 3,
    trim: 5,
    ...overrides,
  });

  it('returns the plan and the shelf packing baseline', () => {
    const reply = solve({
      id: 4,
      request: sheets({
        panels: [
          { width: 1180, height: 350, qty: 18 },
          { width: 1800, height: 350, qty: 6 },
          { width: 600, height: 300, qty: 8 },
        ],
      }),
    });
    if (!reply.ok || reply.kind !== 'sheets') throw new Error('expected a sheet plan');
    expect(reply.plan.sheetsUsed).toBe(5);
    expect(reply.plan.lowerBound).toBe(5);
    expect(reply.shelfSheets).toBe(6);
  });

  it('returns sheet problems as codes the page can translate', () => {
    expect(solve({ id: 5, request: sheets({ trim: 700, panels: [{ width: 10, height: 10, qty: 1 }] }) })).toEqual({
      id: 5,
      ok: false,
      code: 'trimTooLarge',
      params: { trim: 700, width: 2440, height: 1220 },
    });
    expect(
      solve({
        id: 6,
        request: sheets({ panels: [{ width: 2000, height: 1300, qty: 1, label: 'top', rotate: false }] }),
      }),
    ).toEqual({ id: 6, ok: false, code: 'panelTooLarge', params: { name: 'top', width: 2430, height: 1210 } });
    expect(solve({ id: 7, request: sheets({ panels: [{ width: 0, height: 10, qty: 1 }] }) })).toMatchObject({
      ok: false,
      code: 'invalidPanel',
    });
  });

  it('turns a panel that only fits on its side', () => {
    const reply = solve({ id: 8, request: sheets({ panels: [{ width: 1000, height: 2000, qty: 1 }] }) });
    if (!reply.ok || reply.kind !== 'sheets') throw new Error('expected a sheet plan');
    expect(reply.plan.layouts[0].placements[0]).toMatchObject({ width: 2000, height: 1000, rotated: true });
  });
});
