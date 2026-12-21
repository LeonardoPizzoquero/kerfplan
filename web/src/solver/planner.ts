/**
 * Shop-floor cutting plans, ported from `src/kerfplan/planner.py`: several bar
 * sizes, offcuts in stock, saw kerf and reusable leftovers.
 */

import {
  type Bar,
  type ImproveOptions,
  KerfplanError,
  type Multiset,
  bestFill,
  bestOf,
  elements,
  lowerBound,
  usedLength,
} from './algorithms';

export interface Stock {
  length: number;
  /** `null` means unlimited (new bars to buy); a number means limited stock, such as offcuts. */
  qty: number | null;
  label?: string;
}

export interface Piece {
  length: number;
  qty: number;
  label?: string;
}

/** One cutting pattern and how many bars are cut that way. */
export interface PatternUse {
  stockLength: number;
  stockLabel: string;
  pieces: number[];
  count: number;
  leftover: number;
  /** leftover >= minLeftover: goes back to the rack instead of scrap. */
  reusable: boolean;
}

export interface Plan {
  patterns: PatternUse[];
  barsUsed: Record<string, number>;
  materialMm: number;
  piecesMm: number;
  scrapMm: number;
  reusableMm: number;
  kerfMm: number;
  efficiencyPct: number;
  lowerBound: number | null;
}

export interface PlanOptions extends ImproveOptions {
  kerf?: number;
  minLeftover?: number;
}

const stockName = (stock: Stock): string => stock.label || String(stock.length);

/** Python's `round(x, ndigits)` for the values used here (ratios and percentages). */
export function roundTo(value: number, digits: number): number {
  const factor = 10 ** digits;
  return Math.round(value * factor) / factor;
}

type Use = [Stock, Bar, number];

/** Pattern greedy across stock sizes. Each step picks the (stock, pattern) pair with the
 * best utilization; limited stock such as offcuts wins ties. */
function greedyMultiStock(stocks: Stock[], kerf: number, demand: Multiset): Use[] {
  const available = new Map<Stock, number | null>(stocks.map((s) => [s, s.qty]));
  const uses: Use[] = [];
  const pending = (): boolean => [...demand.values()].some((count) => count > 0);
  while (pending()) {
    let best: { key: [number, number, number]; stock: Stock; pattern: Multiset } | null = null;
    for (const stock of stocks) {
      if (available.get(stock) === 0) continue;
      const pattern = bestFill(stock.length + kerf, kerf, demand);
      if (pattern.size === 0) continue;
      const utilization = usedLength(elements(pattern), kerf) / stock.length;
      const key: [number, number, number] = [roundTo(utilization, 6), stock.qty !== null ? 1 : 0, -stock.length];
      if (best === null || greaterThan(key, best.key)) best = { key, stock, pattern };
    }
    if (best === null) throw new KerfplanError('stockRanOut');
    const { stock, pattern } = best;
    let repeats = Math.min(...[...pattern].map(([length, count]) => Math.floor((demand.get(length) ?? 0) / count)));
    const remaining = available.get(stock) ?? null;
    if (remaining !== null) {
      repeats = Math.min(repeats, remaining);
      available.set(stock, remaining - repeats);
    }
    uses.push([stock, elements(pattern), repeats]);
    for (const [length, count] of pattern) demand.set(length, (demand.get(length) ?? 0) - count * repeats);
  }
  return uses;
}

function greaterThan(a: readonly number[], b: readonly number[]): boolean {
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] > b[i];
  return false;
}

/** Group identical bars, most frequent first, ties in order of first appearance. */
function groupBars(bars: Bar[]): Array<[Bar, number]> {
  const groups = new Map<string, [Bar, number]>();
  for (const bar of bars) {
    const sorted = [...bar].sort((a, b) => b - a);
    const key = sorted.join(',');
    const group = groups.get(key);
    if (group) group[1]++;
    else groups.set(key, [sorted, 1]);
  }
  return [...groups.values()].sort((a, b) => b[1] - a[1]);
}

/**
 * Build a cutting plan.
 *
 * @param stocks bar sizes available: `qty: null` for unlimited new bars; a number for
 *   limited stock such as offcuts on the rack, used first when equally good.
 * @param pieces what has to be cut.
 */
export function planCuts(stocks: Stock[], pieces: Piece[], options: PlanOptions = {}): Plan {
  const { kerf = 0, minLeftover = 0, ...improveOptions } = options;
  if (stocks.length === 0) throw new KerfplanError('noStock');
  const longest = Math.max(...stocks.map((s) => s.length));
  for (const piece of pieces) {
    if (piece.length > longest) {
      throw new KerfplanError('pieceTooLong', {
        name: piece.label || piece.length,
        length: piece.length,
        bar: longest,
      });
    }
  }
  const demand: Multiset = new Map();
  for (const piece of pieces) demand.set(piece.length, (demand.get(piece.length) ?? 0) + piece.qty);
  const order = [...demand.entries()].sort((a, b) => b[0] - a[0] || b[1] - a[1]) as Array<[number, number]>;

  let bound: number | null = null;
  let uses: Use[];
  if (stocks.length === 1 && stocks[0].qty === null) {
    const stock = stocks[0];
    uses = groupBars(bestOf(stock.length, kerf, order, improveOptions)).map(([bar, count]) => [stock, bar, count]);
    bound = lowerBound(stock.length, kerf, order);
  } else {
    // Limited stock first, then by length (Python's sort on (qty is None, length) is stable too).
    const ordered = [...stocks].sort((a, b) => Number(a.qty === null) - Number(b.qty === null) || a.length - b.length);
    uses = greedyMultiStock(ordered, kerf, demand);
  }

  const patterns: PatternUse[] = [];
  const barsUsed: Record<string, number> = {};
  let material = 0;
  let piecesMm = 0;
  let scrap = 0;
  let reusable = 0;
  let kerfTotal = 0;
  for (const [stock, bar, count] of uses) {
    const used = usedLength(bar, kerf);
    const piecesLength = bar.reduce((a, b) => a + b, 0);
    const leftover = stock.length - used;
    const keep = minLeftover > 0 && leftover >= minLeftover;
    patterns.push({
      stockLength: stock.length,
      stockLabel: stockName(stock),
      pieces: bar,
      count,
      leftover,
      reusable: keep,
    });
    barsUsed[stockName(stock)] = (barsUsed[stockName(stock)] ?? 0) + count;
    material += stock.length * count;
    piecesMm += piecesLength * count;
    kerfTotal += (used - piecesLength) * count;
    if (keep) reusable += leftover * count;
    else scrap += leftover * count;
  }
  const efficiency = material ? (100 * piecesMm) / material : 100;
  return {
    patterns,
    barsUsed,
    materialMm: material,
    piecesMm,
    scrapMm: scrap,
    reusableMm: reusable,
    kerfMm: kerfTotal,
    efficiencyPct: roundTo(efficiency, 2),
    lowerBound: bound,
  };
}
