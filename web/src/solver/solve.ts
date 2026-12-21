/** One request from the page to the solver, and its answer. Pure, so it is easy to test. */

import { KerfplanError, ffd } from './algorithms';
import { type Plan, planCuts } from './planner';
import { type SheetPlan, planSheets, shelfSheets } from './sheets';
import type { SheetsRequest, SolveRequest } from '../order';

export interface SolveMessage {
  id: number;
  /** Bars (1D) or sheets (2D, `kind: 'sheets'`). */
  request: SolveRequest | SheetsRequest;
  budgetMs?: number;
}

export type SolveReply =
  | {
      id: number;
      ok: true;
      kind: 'bars';
      plan: Plan;
      /** Bars First Fit Decreasing needs, when the comparison applies (one unlimited bar size). */
      ffdBars: number | null;
    }
  | {
      id: number;
      ok: true;
      kind: 'sheets';
      plan: SheetPlan;
      /** Sheets shelf packing (First Fit Decreasing Height) needs, the simple tools' method. */
      shelfSheets: number;
    }
  | { id: number; ok: false; code: KerfplanError['code']; params: KerfplanError['params'] };

const isSheets = (request: SolveRequest | SheetsRequest): request is SheetsRequest =>
  'kind' in request && request.kind === 'sheets';

export function solve({ id, request, budgetMs = 1000 }: SolveMessage): SolveReply {
  try {
    if (isSheets(request)) {
      const { sheetWidth, sheetHeight, panels, kerf, trim } = request;
      const plan = planSheets(sheetWidth, sheetHeight, panels, kerf, trim, { budgetMs });
      const shelf = shelfSheets(sheetWidth, sheetHeight, panels, kerf, trim);
      return { id, ok: true, kind: 'sheets', plan, shelfSheets: shelf };
    }
    const { stocks, pieces, kerf, minLeftover } = request;
    const plan = planCuts(stocks, pieces, { kerf, minLeftover, budgetMs });
    let ffdBars: number | null = null;
    if (stocks.length === 1 && stocks[0].qty === null) {
      const order = pieces.map((p) => [p.length, p.qty] as const);
      ffdBars = ffd(stocks[0].length, kerf, order).length;
    }
    return { id, ok: true, kind: 'bars', plan, ffdBars };
  } catch (error) {
    if (error instanceof KerfplanError) return { id, ok: false, code: error.code, params: error.params };
    throw error;
  }
}
