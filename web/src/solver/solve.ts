/** One request from the page to the solver, and its answer. Pure, so it is easy to test. */

import { KerfplanError, ffd } from './algorithms';
import { type Plan, planCuts } from './planner';
import type { SolveRequest } from '../order';

export interface SolveMessage {
  id: number;
  request: SolveRequest;
  budgetMs?: number;
}

export type SolveReply =
  | {
      id: number;
      ok: true;
      plan: Plan;
      /** Bars First Fit Decreasing needs, when the comparison applies (one unlimited bar size). */
      ffdBars: number | null;
    }
  | { id: number; ok: false; code: KerfplanError['code']; params: KerfplanError['params'] };

export function solve({ id, request, budgetMs = 1000 }: SolveMessage): SolveReply {
  const { stocks, pieces, kerf, minLeftover } = request;
  try {
    const plan = planCuts(stocks, pieces, { kerf, minLeftover, budgetMs });
    let ffdBars: number | null = null;
    if (stocks.length === 1 && stocks[0].qty === null) {
      const order = pieces.map((p) => [p.length, p.qty] as const);
      ffdBars = ffd(stocks[0].length, kerf, order).length;
    }
    return { id, ok: true, plan, ffdBars };
  } catch (error) {
    if (error instanceof KerfplanError) return { id, ok: false, code: error.code, params: error.params };
    throw error;
  }
}
