import { describe, expect, it } from 'vitest';

import fixtures from './__fixtures__/parity.json';
import { type Multiset, bestFill, bfd, ffd, improve, lowerBound, patternGreedy, portfolio } from './algorithms';
import { planCuts } from './planner';
import { PyRandom } from './pyrandom';
import { type Rect, isGuillotine, lowerBoundSheets, planSheets, shelfSheets } from './sheets';

// Generated from the Python library by web/scripts/parity_fixtures.py: the port must agree exactly.
type Order = Array<[number, number]>;
const SEARCH_BUDGET_MS = 600_000;

describe('PyRandom matches CPython random.Random', () => {
  it.each(fixtures.rng)('seed $seed', (c) => {
    const rng = new PyRandom(c.seed);
    expect(c.uint32.map(() => rng.nextUint32())).toEqual(c.uint32);
    expect(c.floats.map(() => rng.random())).toEqual(c.floats);
    expect(c.ranges.map(([n]) => [n, rng.randrange(n)])).toEqual(c.ranges);
    const population = (n: number): number[] => Array.from({ length: n }, (_, i) => i);
    expect(c.samples.map(([n]) => [n, rng.sample(population(n as number), 2)])).toEqual(c.samples);
  });
});

describe('bestFill matches Python best_fill', () => {
  it.each(fixtures.best_fill.map((c, i) => ({ ...c, i })))('case $i', (c) => {
    const demand: Multiset = new Map(c.demand as Order);
    const chosen = [...bestFill(c.capacity, c.kerf, demand)].sort((a, b) => a[0] - b[0]);
    expect(chosen).toEqual(c.chosen);
  });
});

describe('solvers match the Python solvers', () => {
  it.each(fixtures.solvers.map((c, i) => ({ ...c, i })))('instance $i (bar $bar, kerf $kerf)', (c) => {
    const order = c.order as Order;
    expect(lowerBound(c.bar, c.kerf, order)).toBe(c.lower_bound);
    expect(ffd(c.bar, c.kerf, order)).toEqual(c.ffd);
    expect(bfd(c.bar, c.kerf, order)).toEqual(c.bfd);
    expect(patternGreedy(c.bar, c.kerf, order)).toEqual(c.pattern);
    const start = portfolio(c.bar, c.kerf, order);
    expect(start).toEqual(c.portfolio);
    expect(improve(c.bar, c.kerf, start, { budgetMs: SEARCH_BUDGET_MS, seed: 0 })).toEqual(c.improve);
  });
});

describe('planCuts matches Python plan_cuts', () => {
  it.each(fixtures.plans.map((c, i) => ({ ...c, i })))('scenario $i', (c) => {
    const stocks = c.stocks.map(([length, qty, label]) => ({
      length: length as number,
      qty: qty as number | null,
      label: label as string,
    }));
    const pieces = c.pieces.map(([length, qty, label]) => ({
      length: length as number,
      qty: qty as number,
      label: label as string,
    }));
    const plan = planCuts(stocks, pieces, { kerf: c.kerf, minLeftover: c.min_leftover, budgetMs: SEARCH_BUDGET_MS });
    const p = c.plan;
    expect(plan).toEqual({
      patterns: p.patterns.map((u) => ({
        stockLength: u.stock_length,
        stockLabel: u.stock_label,
        pieces: u.pieces,
        count: u.count,
        leftover: u.leftover,
        reusable: u.reusable,
      })),
      barsUsed: p.bars_used,
      materialMm: p.material_mm,
      piecesMm: p.pieces_mm,
      scrapMm: p.scrap_mm,
      reusableMm: p.reusable_mm,
      kerfMm: p.kerf_mm,
      efficiencyPct: p.efficiency_pct,
      lowerBound: p.lower_bound,
    });
  });
});

describe('planSheets matches Python plan_sheets', () => {
  it.each(fixtures.sheets.map((c, i) => ({ ...c, i })))('sheet case $i ($sheet, kerf $kerf, trim $trim)', (c) => {
    const [sheetWidth, sheetHeight] = c.sheet;
    const panels = c.panels.map(([width, height, qty, label, rotate]) => ({
      width: width as number,
      height: height as number,
      qty: qty as number,
      label: label as string,
      rotate: rotate as boolean,
    }));
    expect(lowerBoundSheets(sheetWidth, sheetHeight, panels, c.kerf, c.trim)).toBe(c.lower_bound_sheets);
    expect(shelfSheets(sheetWidth, sheetHeight, panels, c.kerf, c.trim)).toBe(c.shelf);
    const plan = planSheets(sheetWidth, sheetHeight, panels, c.kerf, c.trim, { budgetMs: SEARCH_BUDGET_MS });
    const p = c.plan;
    // largestOffcutAt exists only in TypeScript (the page draws the offcut); Python returns its size.
    const layouts = plan.layouts.map((l) => ({
      placements: l.placements,
      count: l.count,
      piecesArea: l.piecesArea,
      wasteArea: l.wasteArea,
      largestOffcut: l.largestOffcut,
    }));
    for (const {
      largestOffcut: [w, h],
      largestOffcutAt: [x, y],
    } of plan.layouts) {
      expect(x + w).toBeLessThanOrEqual(sheetWidth - c.trim);
      expect(y + h).toBeLessThanOrEqual(sheetHeight - c.trim);
    }
    expect({ ...plan, layouts }).toEqual({
      sheetWidth: p.sheet_width,
      sheetHeight: p.sheet_height,
      kerf: p.kerf,
      trim: p.trim,
      layouts: p.layouts.map((l) => ({
        placements: l.placements,
        count: l.count,
        piecesArea: l.pieces_area,
        wasteArea: l.waste_area,
        largestOffcut: l.largest_offcut,
      })),
      sheetsUsed: p.sheets_used,
      lowerBound: p.lower_bound,
      piecesArea: p.pieces_area,
      efficiencyPct: p.efficiency_pct,
      warnings: p.warnings,
    });
  });
});

describe('isGuillotine matches Python is_guillotine', () => {
  it.each(fixtures.guillotine.map((c, i) => ({ ...c, i })))('case $i', (c) => {
    expect(isGuillotine(c.boxes as unknown as Rect[], c.region as unknown as Rect)).toBe(c.guillotine);
  });
});
