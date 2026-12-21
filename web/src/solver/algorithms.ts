/**
 * Core 1D cutting-stock algorithms, ported from `src/kerfplan/algorithms.py`.
 * Integer lengths in mm. The parity tests check that every function returns
 * exactly what the Python library returns; change both together.
 *
 * Kerf model: every piece consumes its length plus one saw kerf, and a bar of
 * length `barLength` offers `barLength + kerf` of capacity. So n pieces fit
 * when `sum(lengths) + (n - 1) * kerf <= barLength`.
 */

import { PyRandom } from './pyrandom';

export type Bar = number[];
export type Bars = Bar[];
/** `[pieceLength, quantity]` pairs. */
export type Order = ReadonlyArray<readonly [number, number]>;
/** Piece length -> count, like Python's `Counter[int]`. Only positive counts are kept. */
export type Multiset = Map<number, number>;

export type ErrorCode =
  'invalidPiece' | 'pieceTooLong' | 'noStock' | 'stockRanOut' | 'trimTooLarge' | 'invalidPanel' | 'panelTooLarge';

/** A problem with the order itself, with a code the page translates. */
export class KerfplanError extends Error {
  readonly code: ErrorCode;
  readonly params: Record<string, number | string>;

  constructor(code: ErrorCode, params: Record<string, number | string> = {}) {
    super(`${code} ${JSON.stringify(params)}`);
    this.name = 'KerfplanError';
    this.code = code;
    this.params = params;
  }
}

function validate(barLength: number, order: Order): void {
  for (const [length, qty] of order) {
    if (length <= 0 || qty < 0) throw new KerfplanError('invalidPiece', { length, qty });
    if (length > barLength) throw new KerfplanError('pieceTooLong', { length, bar: barLength });
  }
}

const sum = (values: readonly number[]): number => values.reduce((a, b) => a + b, 0);
const descending = (a: number, b: number): number => b - a;

/** Material consumed by a bar's pieces, including the kerf between them. */
export function usedLength(bar: readonly number[], kerf: number): number {
  return sum(bar) + Math.max(0, bar.length - 1) * kerf;
}

export function barFits(barLength: number, kerf: number, bar: readonly number[]): boolean {
  return usedLength(bar, kerf) <= barLength;
}

/** Martello-Toth L2 lower bound on bins, for item sizes that already include the kerf. */
function martelloTothL2(capacity: number, sizes: readonly number[]): number {
  let best = 0;
  const half = capacity / 2;
  const thresholds = [...new Set([0, ...sizes.filter((s) => s <= half)])].sort((a, b) => a - b);
  for (const k of thresholds) {
    let large = 0;
    let medium = 0;
    let mediumSum = 0;
    let smallSum = 0;
    for (const s of sizes) {
      if (s > capacity - k) large++;
      else if (s > half) {
        medium++;
        mediumSum += s;
      } else if (s >= k) smallSum += s;
    }
    const spare = medium * capacity - mediumSum;
    const extra = Math.max(0, Math.ceil((smallSum - spare) / capacity));
    best = Math.max(best, large + medium + extra);
  }
  return best;
}

/** Proven minimum number of bars: max(material bound, Martello-Toth L2). */
export function lowerBound(barLength: number, kerf: number, order: Order): number {
  const capacity = barLength + kerf;
  const sizes = order.flatMap(([length, qty]) => Array<number>(qty).fill(length + kerf));
  const material = sizes.length ? Math.ceil(sum(sizes) / capacity) : 0;
  return Math.max(material, martelloTothL2(capacity, sizes));
}

function expand(order: Order): number[] {
  return order.flatMap(([length, qty]) => Array<number>(qty).fill(length)).sort(descending);
}

/** First Fit Decreasing: the textbook baseline most shop software uses. */
export function ffd(barLength: number, kerf: number, order: Order): Bars {
  validate(barLength, order);
  const capacity = barLength + kerf;
  const bars: Bars = [];
  const free: number[] = [];
  for (const piece of expand(order)) {
    const need = piece + kerf;
    const i = free.findIndex((room) => room >= need);
    if (i >= 0) {
      bars[i].push(piece);
      free[i] -= need;
    } else {
      bars.push([piece]);
      free.push(capacity - need);
    }
  }
  return bars;
}

/** Best Fit Decreasing: put each piece in the bar it fills most tightly. */
export function bfd(barLength: number, kerf: number, order: Order): Bars {
  validate(barLength, order);
  const capacity = barLength + kerf;
  const bars: Bars = [];
  // Sorted by (free room, bar index), as Python's bisect keeps its list of tuples.
  const byRoom: Array<[number, number]> = [];
  const insert = (room: number, index: number): void => {
    let pos = byRoom.findIndex(([r, i]) => r > room || (r === room && i > index));
    if (pos < 0) pos = byRoom.length;
    byRoom.splice(pos, 0, [room, index]);
  };
  for (const piece of expand(order)) {
    const need = piece + kerf;
    const pos = byRoom.findIndex(([room]) => room >= need);
    if (pos >= 0) {
      const [[room, index]] = byRoom.splice(pos, 1);
      bars[index].push(piece);
      insert(room - need, index);
    } else {
      bars.push([piece]);
      insert(capacity - need, bars.length - 1);
    }
  }
  return bars;
}

/** Shift-or on bitsets of `capacity + 1` bits: `target |= source << shift`, truncated. */
function orShifted(target: Uint32Array, source: Uint32Array, shift: number): void {
  const wordShift = shift >>> 5;
  const bitShift = shift & 31;
  for (let i = target.length - 1; i >= wordShift; i--) {
    let value = source[i - wordShift] << bitShift;
    if (bitShift && i - wordShift - 1 >= 0) value |= source[i - wordShift - 1] >>> (32 - bitShift);
    target[i] |= value;
  }
}

function highestBit(bits: Uint32Array): number {
  for (let i = bits.length - 1; i >= 0; i--) {
    if (bits[i]) return i * 32 + 31 - Math.clz32(bits[i]);
  }
  return -1;
}

const hasBit = (bits: Uint32Array, n: number): boolean => ((bits[n >>> 5] >>> (n & 31)) & 1) === 1;

/**
 * Fill ONE bar of the given capacity as fully as possible (exact bounded knapsack).
 * Bitset dynamic programming over reachable lengths, with binary splitting of quantities.
 */
export function bestFill(capacity: number, kerf: number, demand: Multiset): Multiset {
  const chunks: Array<[number, number, number]> = []; // (consumed length, piece length, multiplicity)
  const items = [...demand.entries()].filter(([, qty]) => qty > 0).sort((a, b) => b[0] - a[0]);
  for (const [length, qty] of items) {
    const need = length + kerf;
    let remaining = Math.min(qty, Math.floor(capacity / need));
    let size = 1;
    while (remaining > 0) {
      const take = Math.min(size, remaining);
      chunks.push([need * take, length, take]);
      remaining -= take;
      size *= 2;
    }
  }
  const words = (capacity >>> 5) + 1;
  const validBits = (capacity & 31) + 1;
  const lastMask = validBits === 32 ? 0xffffffff : 2 ** validBits - 1;
  const first = new Uint32Array(words);
  first[0] = 1;
  const reachable = [first]; // reachable[i]: totals reachable with the first i chunks
  for (const [consumed] of chunks) {
    const previous = reachable[reachable.length - 1];
    const next = previous.slice();
    orShifted(next, previous, consumed);
    next[words - 1] &= lastMask;
    reachable.push(next);
  }
  let total = highestBit(reachable[reachable.length - 1]);
  const chosen: Multiset = new Map();
  for (let i = chunks.length - 1; i >= 0; i--) {
    if (hasBit(reachable[i], total)) continue;
    const [consumed, length, take] = chunks[i];
    chosen.set(length, (chosen.get(length) ?? 0) + take);
    total -= consumed;
  }
  return chosen;
}

/** Pieces of a multiset, longest first. */
export function elements(pattern: Multiset): number[] {
  return [...pattern.entries()].flatMap(([length, count]) => Array<number>(count).fill(length)).sort(descending);
}

/** `a - b` for multisets, keeping positive counts only (Python's `Counter.__sub__`). */
function subtract(a: Multiset, b: Multiset): Multiset {
  const result: Multiset = new Map();
  for (const [length, count] of a) {
    const left = count - (b.get(length) ?? 0);
    if (left > 0) result.set(length, left);
  }
  return result;
}

const isEmpty = (m: Multiset): boolean => ![...m.values()].some((count) => count > 0);

function demandOf(order: Order): Multiset {
  const demand: Multiset = new Map();
  for (const [length, qty] of order) demand.set(length, (demand.get(length) ?? 0) + qty);
  return demand;
}

/** Sequential heuristic: cut the fullest possible bar, then repeat that pattern as many
 * times as the remaining demand allows. */
export function patternGreedy(barLength: number, kerf: number, order: Order): Bars {
  validate(barLength, order);
  const capacity = barLength + kerf;
  const demand = demandOf(order);
  const bars: Bars = [];
  while (!isEmpty(demand)) {
    const pattern = bestFill(capacity, kerf, demand);
    const repeats = Math.min(...[...pattern].map(([length, count]) => Math.floor((demand.get(length) ?? 0) / count)));
    const bar = elements(pattern);
    for (let r = 0; r < repeats; r++) bars.push([...bar]);
    for (const [length, count] of pattern) demand.set(length, (demand.get(length) ?? 0) - count * repeats);
  }
  return bars;
}

/** Fewest bars first; among equals, prefer the largest single leftover (most reusable). */
function planKey(barLength: number, kerf: number, bars: Bars): [number, number] {
  const leftovers = bars.map((bar) => barLength - usedLength(bar, kerf));
  return [bars.length, -(leftovers.length ? Math.max(...leftovers) : 0)];
}

/** Run every constructive heuristic and keep the best plan (the first one on ties). */
export function portfolio(barLength: number, kerf: number, order: Order): Bars {
  const plans = [patternGreedy(barLength, kerf, order), bfd(barLength, kerf, order), ffd(barLength, kerf, order)];
  let best = plans[0];
  let bestKey = planKey(barLength, kerf, best);
  for (const plan of plans.slice(1)) {
    const key = planKey(barLength, kerf, plan);
    if (key[0] < bestKey[0] || (key[0] === bestKey[0] && key[1] < bestKey[1])) {
      best = plan;
      bestKey = key;
    }
  }
  return best;
}

export interface ImproveOptions {
  /** Time budget in milliseconds (the Python default is 1 s). */
  budgetMs?: number;
  seed?: number;
}

/**
 * Local search found with evolab. Re-pack the emptiest bar together with two others.
 * If the three fit in two bars, one bar disappears; otherwise the slack is concentrated
 * in one bar, which makes it easier to empty later.
 */
export function improve(barLength: number, kerf: number, bars: Iterable<Bar>, options: ImproveOptions = {}): Bars {
  const { budgetMs = 1000, seed = 0 } = options;
  const rng = new PyRandom(seed);
  const capacity = barLength + kerf;
  const plan = [...bars].map((bar) => [...bar]);
  const deadline = performance.now() + budgetMs;
  let stale = 0;
  while (plan.length > 2 && performance.now() < deadline && stale < 4000) {
    plan.sort((a, b) => usedLength(a, kerf) - usedLength(b, kerf));
    const emptiest = rng.random() < 0.7 ? 0 : rng.randrange(Math.min(5, plan.length));
    const others = plan.map((_, i) => i).filter((i) => i !== emptiest);
    const picked = [emptiest, ...rng.sample(others, 2)];
    const pool: Multiset = new Map();
    for (const i of picked) for (const piece of plan[i]) pool.set(piece, (pool.get(piece) ?? 0) + 1);
    const first = bestFill(capacity, kerf, pool);
    let rest = subtract(pool, first);
    const second = isEmpty(rest) ? new Map<number, number>() : bestFill(capacity, kerf, rest);
    rest = subtract(rest, second);
    const repacked: Bars = [elements(first)];
    if (!isEmpty(second)) repacked.push(elements(second));
    if (!isEmpty(rest)) {
      const last = elements(rest);
      const noGain = usedLength(last, kerf) >= usedLength(plan[emptiest], kerf);
      if (usedLength(last, kerf) > barLength || noGain) {
        stale++;
        continue;
      }
      repacked.push(last);
    }
    for (const i of [...picked].sort(descending)) plan.splice(i, 1);
    plan.push(...repacked);
    stale = repacked.length < 3 ? 0 : stale + 1;
  }
  return plan;
}

/** Default solver: portfolio of constructive heuristics, then local search.
 * Skips the search when the plan already meets the proven lower bound. */
export function bestOf(barLength: number, kerf: number, order: Order, options: ImproveOptions = {}): Bars {
  let bars = portfolio(barLength, kerf, order);
  if (bars.length > lowerBound(barLength, kerf, order)) bars = improve(barLength, kerf, bars, options);
  return bars;
}

export const SOLVERS = {
  ffd,
  bfd,
  pattern: patternGreedy,
  portfolio,
  best: bestOf,
} as const;
