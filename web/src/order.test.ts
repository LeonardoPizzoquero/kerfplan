import { describe, expect, it } from 'vitest';

import { translator } from './i18n';
import { EXAMPLES, type OrderForm, exampleForm, parseOrder, planToCsv } from './order';
import { planCuts } from './solver/planner';

const form = (overrides: Partial<OrderForm> = {}): OrderForm => ({
  stocks: [{ id: 1, length: '6000', qty: '', label: '' }],
  pieces: [{ id: 2, length: '1200', qty: '3', label: 'post' }],
  kerf: '3',
  minLeftover: '',
  ...overrides,
});

describe('parseOrder', () => {
  it('turns the form into a solver request; empty quantity means unlimited stock', () => {
    expect(parseOrder(form())).toEqual({
      ok: true,
      request: {
        stocks: [{ length: 6000, qty: null, label: '' }],
        pieces: [{ length: 1200, qty: 3, label: 'post' }],
        kerf: 3,
        minLeftover: 0,
      },
    });
  });

  it('flags every invalid field', () => {
    const parsed = parseOrder(
      form({
        stocks: [{ id: 1, length: '6.5', qty: '0', label: '' }],
        pieces: [{ id: 2, length: '', qty: '-1', label: '' }],
        kerf: 'x',
      }),
    );
    expect(parsed.ok).toBe(false);
    if (parsed.ok) return;
    expect(parsed.error).toBe('errorInvalidNumber');
    expect([...parsed.invalid].sort()).toEqual([
      'kerf',
      'piece-2-length',
      'piece-2-qty',
      'stock-1-length',
      'stock-1-qty',
    ]);
  });

  it('needs at least one piece and one stock', () => {
    expect(parseOrder(form({ pieces: [] }))).toMatchObject({ ok: false, error: 'errorNoPieces' });
    expect(parseOrder(form({ stocks: [] }))).toMatchObject({ ok: false, error: 'errorNoStock' });
  });

  it('accepts every built-in example', () => {
    for (const example of EXAMPLES) expect(parseOrder(exampleForm(example)).ok).toBe(true);
  });
});

describe('planToCsv', () => {
  const plan = planCuts([{ length: 1000, qty: null }], [{ length: 400, qty: 3 }], { kerf: 0, minLeftover: 150 });

  it('uses the CLI columns in English', () => {
    expect(planToCsv(plan, translator('en'))).toBe(
      'count,stock,cuts_mm,leftover_mm,reusable\n1,1000,400 + 400,200,yes\n1,1000,400,600,yes\n',
    );
  });

  it('uses semicolons in Portuguese, so Excel in pt-BR opens it as columns', () => {
    expect(planToCsv(plan, translator('pt-BR')).split('\n')[0]).toBe(
      'quantidade;barra;cortes_mm;sobra_mm;reaproveitar',
    );
  });
});
