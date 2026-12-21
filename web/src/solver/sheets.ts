/**
 * 2D sheet cutting, ported from `src/kerfplan/sheets.py`: rectangular panels from rectangular
 * sheets with guillotine cuts only, saw kerf, edge trim, and panels whose grain fixes their
 * orientation. The parity tests check that every function returns exactly what the Python
 * library returns; change both together.
 *
 * Kerf model, as in 1D: every panel consumes its size plus one kerf in each direction, and the
 * usable area of a sheet offers its size plus one kerf.
 */

import { KerfplanError } from './algorithms';
import { roundTo } from './planner';
import { PyRandom } from './pyrandom';

/** x, y, width, height. */
export type Rect = readonly [number, number, number, number];

const FITS = ['area', 'short-side', 'long-side'] as const;
const SPLITS = ['short-leftover', 'long-leftover', 'min-area', 'max-area'] as const;
const ORDERS = ['area', 'max-side', 'perimeter', 'height', 'width'] as const;
const MAX_STALE = 300;

type Fit = (typeof FITS)[number];
type Split = (typeof SPLITS)[number];
type SortOrder = (typeof ORDERS)[number];

/** A panel the order needs: `qty` panels of `width` × `height` mm. */
export interface Panel {
  width: number;
  height: number;
  qty: number;
  label?: string;
  /** `false` when the grain (or a pattern) fixes the orientation. Defaults to `true`. */
  rotate?: boolean;
}

/** A panel on a sheet. Coordinates are in mm from the sheet's corner, trim included. */
export interface Placement {
  x: number;
  y: number;
  /** As placed, after any rotation. */
  width: number;
  height: number;
  rotated: boolean;
  label: string;
}

/** One way of cutting a sheet, and how many sheets are cut that way. */
export interface SheetLayout {
  placements: Placement[];
  count: number;
  piecesArea: number;
  wasteArea: number;
  /** The biggest leftover rectangle, ready to cut: [width, height]. */
  largestOffcut: [number, number];
  /**
   * Where that offcut starts on the sheet (trim included). Not in the Python result: the web
   * app needs it to draw the offcut.
   */
  largestOffcutAt: [number, number];
}

export interface SheetPlan {
  sheetWidth: number;
  sheetHeight: number;
  kerf: number;
  trim: number;
  layouts: SheetLayout[];
  sheetsUsed: number;
  lowerBound: number;
  piecesArea: number;
  efficiencyPct: number;
  warnings: string[];
}

interface Item {
  /** Position in the expanded order, which fixes ties. */
  index: number;
  /** Inflated by the kerf. */
  width: number;
  height: number;
  rotate: boolean;
}

/** x, y, w, h, item, rotated. */
type Placed = [number, number, number, number, number, boolean];

interface Sheet {
  free: Rect[];
  placed: Placed[];
  /** Inflated area of the panels on it. */
  used: number;
}

/** Python's tuple comparison for tuples of numbers and booleans (False < True). */
function less(a: ReadonlyArray<number | boolean>, b: ReadonlyArray<number | boolean>): boolean {
  for (let i = 0; i < a.length; i++) {
    const x = Number(a[i]);
    const y = Number(b[i]);
    if (x !== y) return x < y;
  }
  return false;
}

function orientations(item: Item): Array<[number, number, boolean]> {
  const shapes: Array<[number, number, boolean]> = [[item.width, item.height, false]];
  if (item.rotate && item.width !== item.height) shapes.push([item.height, item.width, true]);
  return shapes;
}

function score(fit: Fit, freeW: number, freeH: number, w: number, h: number): [number, number] {
  const dw = freeW - w;
  const dh = freeH - h;
  if (fit === 'area') return [freeW * freeH - w * h, Math.min(dw, dh)];
  if (fit === 'short-side') return [Math.min(dw, dh), Math.max(dw, dh)];
  return [Math.max(dw, dh), Math.min(dw, dh)];
}

/** Guillotine split of a free rectangle after placing w × h in its corner. */
function split(rule: Split, free: Rect, w: number, h: number): Rect[] {
  const [x, y, fw, fh] = free;
  const dw = fw - w;
  const dh = fh - h;
  let horizontal: boolean;
  if (rule === 'short-leftover') horizontal = dw < dh;
  else if (rule === 'long-leftover') horizontal = dw >= dh;
  else {
    const largestH = Math.max(fw * dh, dw * h); // horizontal cut: full-width strip below
    const largestV = Math.max(dw * fh, w * dh); // vertical cut: full-height strip to the right
    horizontal = rule === 'max-area' ? largestH >= largestV : largestH < largestV;
  }
  const parts: Rect[] = horizontal
    ? [
        [x, y + h, fw, dh],
        [x + w, y, dw, h],
      ]
    : [
        [x + w, y, dw, fh],
        [x, y + h, w, dh],
      ];
  return parts.filter((p) => p[2] > 0 && p[3] > 0);
}

/** Global best fit over every open sheet; a new sheet only when nothing fits. */
function pack(items: readonly Item[], width: number, height: number, fit: Fit, rule: Split): Sheet[] {
  const sheets: Sheet[] = [];
  for (const item of items) {
    // key: score (two numbers), sheet, free rectangle, rotated
    let bestKey: [number, number, number, number, boolean] | null = null;
    let s = -1;
    let f = -1;
    let w = 0;
    let h = 0;
    let rotated = false;
    for (let si = 0; si < sheets.length; si++) {
      const free = sheets[si].free;
      for (let fi = 0; fi < free.length; fi++) {
        const [, , fw, fh] = free[fi];
        for (const [ow, oh, turned] of orientations(item)) {
          if (ow <= fw && oh <= fh) {
            const key: [number, number, number, number, boolean] = [...score(fit, fw, fh, ow, oh), si, fi, turned];
            if (bestKey === null || less(key, bestKey)) {
              bestKey = key;
              [s, f, w, h, rotated] = [si, fi, ow, oh, turned];
            }
          }
        }
      }
    }
    if (bestKey === null) {
      sheets.push({ free: [[0, 0, width, height]], placed: [], used: 0 });
      s = sheets.length - 1;
      f = 0;
      const shapes = orientations(item).filter(([sw, sh]) => sw <= width && sh <= height);
      const keyOf = (o: [number, number, boolean]) => [...score(fit, width, height, o[0], o[1]), o[2]];
      // min() keeps the first of equal keys.
      let chosen = shapes[0];
      for (const shape of shapes.slice(1)) if (less(keyOf(shape), keyOf(chosen))) chosen = shape;
      [w, h, rotated] = chosen;
    }
    const sheet = sheets[s];
    const [free] = sheet.free.splice(f, 1);
    sheet.placed.push([free[0], free[1], w, h, item.index, rotated]);
    sheet.used += w * h;
    sheet.free.push(...split(rule, free, w, h));
  }
  return sheets;
}

function ordered(items: readonly Item[], order: SortOrder): Item[] {
  const value = (item: Item): number => {
    const w = item.width;
    const h = item.height;
    switch (order) {
      case 'area':
        return w * h;
      case 'max-side':
        return Math.max(w, h);
      case 'perimeter':
        return w + h;
      case 'height':
        return h;
      case 'width':
        return w;
    }
  };
  return [...items].sort((a, b) => value(b) - value(a) || a.index - b.index);
}

/** Fewest sheets first; among equals, the emptiest possible last sheet (most reusable). */
function planKey(sheets: readonly Sheet[]): [number, number] {
  return [sheets.length, sheets.length ? Math.min(...sheets.map((s) => s.used)) : 0];
}

function portfolio(items: readonly Item[], width: number, height: number): Sheet[] {
  let best: Sheet[] | null = null;
  for (const order of ORDERS) {
    const sorted = ordered(items, order);
    for (const fit of FITS) {
      for (const rule of SPLITS) {
        const sheets = pack(sorted, width, height, fit, rule);
        if (best === null || less(planKey(sheets), planKey(best))) best = sheets;
      }
    }
  }
  return best ?? [];
}

export interface SheetSearchOptions {
  /** Time budget in milliseconds for the local search (the Python default is 1 s). */
  budgetMs?: number;
  seed?: number;
}

/** Local search: repack the emptiest sheet together with one or two others. Fewer sheets is a
 * win; the same number with an emptier weakest sheet is kept as a step. */
function improve(
  sheets: readonly Sheet[],
  items: readonly Item[],
  width: number,
  height: number,
  { budgetMs = 1000, seed = 0 }: SheetSearchOptions,
): Sheet[] {
  const rng = new PyRandom(seed);
  let plan = [...sheets];
  const deadline = performance.now() + budgetMs;
  let stale = 0;
  while (plan.length > 1 && performance.now() < deadline && stale < MAX_STALE) {
    plan.sort((a, b) => a.used - b.used);
    const emptiest = rng.random() < 0.7 ? 0 : rng.randrange(Math.min(4, plan.length));
    const others = plan.map((_, i) => i).filter((i) => i !== emptiest);
    const picked = [emptiest, ...rng.sample(others, Math.min(2, others.length))];
    const pool = picked.flatMap((i) => plan[i].placed.map((p) => items[p[4]]));
    const order = ORDERS[rng.randrange(ORDERS.length)];
    const fit = FITS[rng.randrange(FITS.length)];
    const rule = SPLITS[rng.randrange(SPLITS.length)];
    const repacked = pack(ordered(pool, order), width, height, fit, rule);
    const fewer = repacked.length < picked.length;
    const lighter = repacked.length === picked.length && Math.min(...repacked.map((s) => s.used)) < plan[emptiest].used;
    if (!(fewer || lighter)) {
      stale++;
      continue;
    }
    const gone = new Set(picked);
    plan = plan.filter((_, i) => !gone.has(i));
    plan.push(...repacked);
    stale = fewer ? 0 : stale + 1;
  }
  return plan;
}

/**
 * Proven minimum number of sheets: max(area bound, panels that can never share a sheet).
 *
 * Two panels that are wider than half the sheet and taller than half the sheet, in every
 * orientation they may take, overlap wherever they go, so each needs a sheet of its own.
 */
export function lowerBoundSheets(
  sheetWidth: number,
  sheetHeight: number,
  panels: readonly Panel[],
  kerf = 0,
  trim = 0,
): number {
  const width = sheetWidth - 2 * trim + kerf;
  const height = sheetHeight - 2 * trim + kerf;
  let area = 0;
  let big = 0;
  for (const panel of panels) {
    const w = panel.width + kerf;
    const h = panel.height + kerf;
    area += w * h * panel.qty;
    const shapes: Array<[number, number]> =
      (panel.rotate ?? true)
        ? [
            [w, h],
            [h, w],
          ]
        : [[w, h]];
    const fitting = shapes.filter(([a, b]) => a <= width && b <= height);
    if (fitting.length && fitting.every(([a, b]) => 2 * a > width && 2 * b > height)) big += panel.qty;
  }
  return Math.max(area ? Math.ceil(area / (width * height)) : 0, big);
}

/** A straight cut across the region along `axis` (0 = vertical, 1 = horizontal) that crosses
 * no box and leaves boxes on both sides: [first part, second part, cut position]. */
function guillotineSplit(boxes: readonly Rect[], region: Rect, axis: 0 | 1): [Rect, Rect, number] | null {
  const lo = region[axis];
  const hi = region[axis] + region[axis + 2];
  const cuts = [...new Set(boxes.map((b) => b[axis] + b[axis + 2]))].sort((a, b) => a - b);
  for (const cut of cuts) {
    if (!(lo < cut && cut < hi) || boxes.some((b) => b[axis] < cut && cut < b[axis] + b[axis + 2])) continue;
    if (!boxes.some((b) => b[axis] >= cut)) continue;
    const [x, y, w, h] = region;
    if (axis === 0) return [[x, y, cut - x, h], [cut, y, x + w - cut, h], cut];
    return [[x, y, w, cut - y], [x, cut, w, y + h - cut], cut];
  }
  return null;
}

/** True if straight cuts across the whole piece being cut can separate every box. */
export function isGuillotine(boxes: readonly Rect[], region: Rect): boolean {
  if (boxes.length <= 1) return true;
  for (const axis of [0, 1] as const) {
    const found = guillotineSplit(boxes, region, axis);
    if (found === null) continue;
    const [first, second, cut] = found;
    const before = boxes.filter((b) => b[axis] + b[axis + 2] <= cut);
    const after = boxes.filter((b) => b[axis] >= cut);
    return isGuillotine(before, first) && isGuillotine(after, second);
  }
  return false;
}

const sameRect = (a: Rect, b: Rect): boolean => a[0] === b[0] && a[1] === b[1] && a[2] === b[2] && a[3] === b[3];

/** Free rectangles plus the unions of neighbours that share a whole edge. */
function merged(free: readonly Rect[]): Rect[] {
  const rects = [...free];
  let changed = true;
  while (changed) {
    changed = false;
    // Python's enumerate() sees rectangles appended during the loop; so do these index loops.
    for (let i = 0; i < rects.length; i++) {
      const [ax, ay, aw, ah] = rects[i];
      for (let j = 0; j < rects.length; j++) {
        if (i === j) continue;
        const [bx, by, bw, bh] = rects[j];
        let union: Rect;
        if (ay === by && ah === bh && ax + aw === bx) union = [ax, ay, aw + bw, ah];
        else if (ax === bx && aw === bw && ay + ah === by) union = [ax, ay, aw, ah + bh];
        else continue;
        if (!rects.some((r) => sameRect(r, union))) {
          rects.push(union);
          changed = true;
        }
      }
    }
  }
  return rects;
}

/** The biggest leftover rectangle the saw can still cut out in one piece: [x, y, w, h]. */
function largestFree(sheet: Sheet, kerf: number, width: number, height: number): Rect {
  const boxes: Rect[] = sheet.placed.map(([x, y, w, h]) => [x, y, w, h]);
  const candidates = merged(sheet.free).sort(
    (a, b) => b[2] * b[3] - a[2] * a[3] || b[2] - a[2] || b[3] - a[3] || a[0] - b[0] || a[1] - b[1],
  );
  for (const [x, y, w, h] of candidates) {
    if (isGuillotine([...boxes, [x, y, w, h]], [0, 0, width, height])) {
      return [x, y, Math.max(0, w - kerf), Math.max(0, h - kerf)];
    }
  }
  return [0, 0, 0, 0];
}

/**
 * Build a 2D cutting plan with guillotine cuts.
 *
 * @param sheetWidth, sheetHeight size of the sheets to buy, in mm.
 * @param panels what has to be cut; `rotate: false` keeps a panel's orientation (grain).
 * @param kerf saw blade width in mm. `trim`: edge cut off on every side of a sheet, in mm.
 */
export function planSheets(
  sheetWidth: number,
  sheetHeight: number,
  panels: readonly Panel[],
  kerf = 0,
  trim = 0,
  options: SheetSearchOptions = {},
): SheetPlan {
  const width = sheetWidth - 2 * trim;
  const height = sheetHeight - 2 * trim;
  if (width <= 0 || height <= 0)
    throw new KerfplanError('trimTooLarge', { trim, width: sheetWidth, height: sheetHeight });
  const items: Item[] = [];
  const labels: string[] = [];
  for (const panel of panels) {
    const rotate = panel.rotate ?? true;
    const label = panel.label ?? '';
    if (panel.width <= 0 || panel.height <= 0 || panel.qty < 0) {
      throw new KerfplanError('invalidPanel', { width: panel.width, height: panel.height, qty: panel.qty });
    }
    const fits = panel.width <= width && panel.height <= height;
    const fitsRotated = rotate && panel.height <= width && panel.width <= height;
    if (!(fits || fitsRotated)) {
      throw new KerfplanError('panelTooLarge', {
        name: label || `${panel.width}×${panel.height}`,
        width,
        height,
      });
    }
    for (let i = 0; i < panel.qty; i++) {
      items.push({ index: items.length, width: panel.width + kerf, height: panel.height + kerf, rotate });
      labels.push(label);
    }
  }
  const capacityW = width + kerf;
  const capacityH = height + kerf;
  const bound = lowerBoundSheets(sheetWidth, sheetHeight, panels, kerf, trim);
  let sheets = portfolio(items, capacityW, capacityH);
  if (sheets.length > bound) sheets = improve(sheets, items, capacityW, capacityH, options);

  const sheetArea = sheetWidth * sheetHeight;
  const groups = new Map<string, SheetLayout>();
  for (const sheet of sheets) {
    const placements = sheet.placed
      .map(([x, y, w, h, index, rotated]): Placement => ({
        x: x + trim,
        y: y + trim,
        width: w - kerf,
        height: h - kerf,
        rotated,
        label: labels[index],
      }))
      .sort((a, b) => a.y - b.y || a.x - b.x);
    const key = JSON.stringify(placements.map((p) => [p.x, p.y, p.width, p.height, p.rotated, p.label]));
    const group = groups.get(key);
    if (group) {
      group.count++;
      continue;
    }
    const pieces = placements.reduce((total, p) => total + p.width * p.height, 0);
    const [ox, oy, ow, oh] = largestFree(sheet, kerf, capacityW, capacityH);
    groups.set(key, {
      placements,
      count: 1,
      piecesArea: pieces,
      wasteArea: sheetArea - pieces,
      largestOffcut: [ow, oh],
      largestOffcutAt: [ox + trim, oy + trim],
    });
  }
  const layouts = [...groups.values()].sort((a, b) => b.count - a.count);
  const piecesArea = panels.reduce((total, p) => total + p.width * p.height * p.qty, 0);
  const efficiency = sheets.length ? (100 * piecesArea) / (sheets.length * sheetArea) : 100;
  return {
    sheetWidth,
    sheetHeight,
    kerf,
    trim,
    layouts,
    sheetsUsed: sheets.length,
    lowerBound: bound,
    piecesArea,
    efficiencyPct: roundTo(efficiency, 2),
    warnings: [],
  };
}

/**
 * Sheets used by shelf packing, First Fit Decreasing Height: the level-by-level method simple
 * cutting tools use, and the baseline of `benchmarks/sheets.py` (`shelf_ffdh`). Panels sorted
 * by height fill rows left to right, a new row when the width runs out, a new sheet when the
 * height does. A panel is rotated only to make it lie flat.
 */
export function shelfSheets(
  sheetWidth: number,
  sheetHeight: number,
  panels: readonly Panel[],
  kerf = 0,
  trim = 0,
): number {
  const width = sheetWidth - 2 * trim + kerf;
  const height = sheetHeight - 2 * trim + kerf;
  const items: Array<[number, number]> = [];
  for (const p of panels) {
    let w = p.width + kerf;
    let h = p.height + kerf;
    if ((p.rotate ?? true) && (h > w || w > width)) [w, h] = [h, w];
    for (let i = 0; i < p.qty; i++) items.push([w, h]);
  }
  items.sort((a, b) => b[1] - a[1] || b[0] - a[0]);
  const sheets: Array<Array<[number, number]>> = []; // sheet -> shelves [shelf height, used width]
  for (const [w, h] of items) {
    let placed = false;
    for (const shelves of sheets) {
      for (const shelf of shelves) {
        if (h <= shelf[0] && shelf[1] + w <= width) {
          shelf[1] += w;
          placed = true;
          break;
        }
      }
      if (!placed && shelves.reduce((total, s) => total + s[0], 0) + h <= height) {
        shelves.push([h, w]);
        placed = true;
      }
      if (placed) break;
    }
    if (!placed) sheets.push([[h, w]]);
  }
  return sheets.length;
}
