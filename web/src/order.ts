/** The order form's state, its validation, the built-in examples and the CSV export. */

import type { Translator } from './i18n';
import type { Piece, Plan, Stock } from './solver/planner';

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
