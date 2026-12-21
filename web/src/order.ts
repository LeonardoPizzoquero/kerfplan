/** The order forms (bars and sheets): their state, validation, built-in examples and CSV export. */

import type { Translator } from './i18n';
import type { Piece, Plan, Stock } from './solver/planner';
import type { Panel, SheetPlan } from './solver/sheets';

/** What the page cuts: bars (1D) or sheets (2D). */
export type Mode = 'bars' | 'sheets';

export interface StockRow {
  id: number;
  length: string;
  /** Empty means unlimited. */
  qty: string;
  label: string;
}

export interface PieceRow {
  id: number;
  length: string;
  qty: string;
  label: string;
}

export interface OrderForm {
  stocks: StockRow[];
  pieces: PieceRow[];
  kerf: string;
  minLeftover: string;
}

export interface SolveRequest {
  stocks: Stock[];
  pieces: Piece[];
  kerf: number;
  minLeftover: number;
}

export type ParseResult =
  | { ok: true; request: SolveRequest }
  | { ok: false; error: 'errorInvalidNumber' | 'errorNoPieces' | 'errorNoStock'; invalid: Set<string> };

let nextId = 1;
export const newId = (): number => nextId++;

const parseWhole = (text: string): number | null => {
  const trimmed = text.trim();
  return /^\d+$/.test(trimmed) ? Number(trimmed) : null;
};

/** Validate the form. `invalid` holds field keys such as `stock-3-length` to highlight. */
export function parseOrder(form: OrderForm): ParseResult {
  const invalid = new Set<string>();
  const stocks: Stock[] = [];
  for (const row of form.stocks) {
    const length = parseWhole(row.length);
    const qty = row.qty.trim() === '' ? null : parseWhole(row.qty);
    if (length === null || length === 0) invalid.add(`stock-${row.id}-length`);
    if (row.qty.trim() !== '' && (qty === null || qty === 0)) invalid.add(`stock-${row.id}-qty`);
    if (length && (qty === null || qty > 0)) stocks.push({ length, qty, label: row.label.trim() });
  }
  const pieces: Piece[] = [];
  for (const row of form.pieces) {
    const length = parseWhole(row.length);
    const qty = parseWhole(row.qty);
    if (length === null || length === 0) invalid.add(`piece-${row.id}-length`);
    if (qty === null || qty === 0) invalid.add(`piece-${row.id}-qty`);
    if (length && qty) pieces.push({ length, qty, label: row.label.trim() });
  }
  const kerf = parseWhole(form.kerf);
  const minLeftover = form.minLeftover.trim() === '' ? 0 : parseWhole(form.minLeftover);
  if (kerf === null) invalid.add('kerf');
  if (minLeftover === null) invalid.add('minLeftover');
  if (invalid.size > 0) return { ok: false, error: 'errorInvalidNumber', invalid };
  if (stocks.length === 0) return { ok: false, error: 'errorNoStock', invalid };
  if (pieces.length === 0) return { ok: false, error: 'errorNoPieces', invalid };
  return { ok: true, request: { stocks, pieces, kerf: kerf ?? 0, minLeftover: minLeftover ?? 0 } };
}

type ExampleKey = 'exampleMetalwork' | 'exampleWoodwork' | 'exampleAluminium';

interface Example {
  key: ExampleKey;
  stocks: Array<[number, number | null, string]>;
  pieces: Array<[number, number, string]>;
  kerf: number;
  minLeftover: number;
}

/** Built-in examples. Labels stay short and language-neutral. */
export const EXAMPLES: Example[] = [
  {
    key: 'exampleMetalwork',
    stocks: [
      [6000, null, ''],
      [2400, 3, ''],
    ],
    pieces: [
      [2300, 6, 'A'],
      [1200, 10, 'B'],
      [850, 25, 'C'],
      [430, 40, 'D'],
    ],
    kerf: 3,
    minLeftover: 300,
  },
  {
    key: 'exampleWoodwork',
    stocks: [[3000, null, '']],
    pieces: [
      [780, 12, 'A'],
      [560, 16, 'B'],
      [340, 20, 'C'],
    ],
    kerf: 3,
    minLeftover: 400,
  },
  {
    key: 'exampleAluminium',
    stocks: [[6000, null, '']],
    pieces: [
      [1960, 6, 'A'],
      [1480, 2, 'B'],
      [1450, 4, 'C'],
      [860, 10, 'D'],
    ],
    kerf: 4,
    minLeftover: 500,
  },
];

export function exampleForm(example: Example): OrderForm {
  return {
    stocks: example.stocks.map(([length, qty, label]) => ({
      id: newId(),
      length: String(length),
      qty: qty === null ? '' : String(qty),
      label,
    })),
    pieces: example.pieces.map(([length, qty, label]) => ({
      id: newId(),
      length: String(length),
      qty: String(qty),
      label,
    })),
    kerf: String(example.kerf),
    minLeftover: String(example.minLeftover),
  };
}

function csvCell(value: string, delimiter: string): string {
  return /["\n\r]/.test(value) || value.includes(delimiter) ? `"${value.replaceAll('"', '""')}"` : value;
}

/** The plan as CSV, in the same columns as the CLI's `--csv-out`. */
export function planToCsv(plan: Plan, tr: Translator): string {
  const d = tr.csvDelimiter;
  const rows = plan.patterns.map((p) =>
    [String(p.count), p.stockLabel, p.pieces.join(' + '), String(p.leftover), tr.t(p.reusable ? 'yes' : 'no')]
      .map((cell) => csvCell(cell, d))
      .join(d),
  );
  return [tr.t('csvHeader'), ...rows].join('\n') + '\n';
}

// Sheets (2D)

export interface PanelRow {
  id: number;
  width: string;
  height: string;
  qty: string;
  label: string;
  /** Keep the grain: the panel may not be turned (rotate = false). */
  grain: boolean;
}

export interface SheetsForm {
  width: string;
  height: string;
  kerf: string;
  trim: string;
  panels: PanelRow[];
}

export interface SheetsRequest {
  kind: 'sheets';
  sheetWidth: number;
  sheetHeight: number;
  panels: Panel[];
  kerf: number;
  trim: number;
}

export type SheetsParseResult =
  | { ok: true; request: SheetsRequest }
  | { ok: false; error: 'errorInvalidSheetNumber' | 'errorNoPanels'; invalid: Set<string> };

/** Validate the sheets form. `invalid` holds field keys such as `panel-3-width` to highlight. */
export function parseSheets(form: SheetsForm): SheetsParseResult {
  const invalid = new Set<string>();
  const sheetWidth = parseWhole(form.width);
  const sheetHeight = parseWhole(form.height);
  if (!sheetWidth) invalid.add('sheetWidth');
  if (!sheetHeight) invalid.add('sheetHeight');
  const panels: Panel[] = [];
  for (const row of form.panels) {
    const width = parseWhole(row.width);
    const height = parseWhole(row.height);
    const qty = parseWhole(row.qty);
    if (!width) invalid.add(`panel-${row.id}-width`);
    if (!height) invalid.add(`panel-${row.id}-height`);
    if (!qty) invalid.add(`panel-${row.id}-qty`);
    if (width && height && qty) panels.push({ width, height, qty, label: row.label.trim(), rotate: !row.grain });
  }
  const kerf = parseWhole(form.kerf);
  const trim = form.trim.trim() === '' ? 0 : parseWhole(form.trim);
  if (kerf === null) invalid.add('sheetKerf');
  if (trim === null) invalid.add('trim');
  if (invalid.size > 0) return { ok: false, error: 'errorInvalidSheetNumber', invalid };
  if (panels.length === 0) return { ok: false, error: 'errorNoPanels', invalid };
  return {
    ok: true,
    request: {
      kind: 'sheets',
      sheetWidth: sheetWidth ?? 0,
      sheetHeight: sheetHeight ?? 0,
      panels,
      kerf: kerf ?? 0,
      trim: trim ?? 0,
    },
  };
}

type SheetsExampleKey = 'exampleWardrobe' | 'examplePlywood' | 'exampleGlass';

interface SheetsExample {
  key: SheetsExampleKey;
  sheet: [number, number];
  /** width, height, quantity, label, keep the grain */
  panels: Array<[number, number, number, string, boolean]>;
  kerf: number;
  trim: number;
}

/** Built-in sheet examples. Labels stay short and language-neutral. */
export const SHEET_EXAMPLES: SheetsExample[] = [
  {
    key: 'exampleWardrobe',
    sheet: [2750, 1850],
    panels: [
      [2400, 550, 4, 'A', false],
      [900, 550, 8, 'B', false],
      [900, 530, 8, 'C', false],
      [2396, 446, 4, 'D', true],
      [900, 150, 6, 'E', false],
    ],
    kerf: 4,
    trim: 10,
  },
  {
    key: 'examplePlywood',
    sheet: [2440, 1220],
    panels: [
      [1180, 350, 18, 'A', false],
      [1800, 350, 6, 'B', false],
      [600, 300, 8, 'C', false],
    ],
    kerf: 3,
    trim: 5,
  },
  {
    key: 'exampleGlass',
    sheet: [3210, 2250],
    panels: [
      [1000, 700, 9, 'A', true],
      [700, 500, 12, 'B', true],
      [1500, 400, 4, 'C', true],
    ],
    kerf: 0,
    trim: 10,
  },
];

export function sheetsExampleForm(example: SheetsExample): SheetsForm {
  return {
    width: String(example.sheet[0]),
    height: String(example.sheet[1]),
    kerf: String(example.kerf),
    trim: String(example.trim),
    panels: example.panels.map(([width, height, qty, label, grain]) => ({
      id: newId(),
      width: String(width),
      height: String(height),
      qty: String(qty),
      label,
      grain,
    })),
  };
}

export const emptyPanelRow = (): PanelRow => ({ id: newId(), width: '', height: '', qty: '', label: '', grain: false });

/** Every panel position, in the same columns as the CLI's `kerfplan sheets --csv-out`. */
export function sheetPlanToCsv(plan: SheetPlan, tr: Translator): string {
  const d = tr.csvDelimiter;
  const rows = plan.layouts.flatMap((layout, i) =>
    layout.placements.map((p) =>
      [
        String(i + 1),
        String(layout.count),
        String(p.x),
        String(p.y),
        String(p.width),
        String(p.height),
        tr.t(p.rotated ? 'yes' : 'no'),
        p.label,
      ]
        .map((cell) => csvCell(cell, d))
        .join(d),
    ),
  );
  return [tr.t('sheetsCsvHeader'), ...rows].join('\n') + '\n';
}
