import { describe, expect, it } from 'vitest';

import { translator } from './i18n';
import {
  EXAMPLES,
  type OrderForm,
  SHEET_EXAMPLES,
  type SheetsForm,
  exampleForm,
  parseOrder,
  parseSheets,
  planToCsv,
  sheetPlanToCsv,
  sheetsExampleForm,
} from './order';
import { planCuts } from './solver/planner';
import { planSheets } from './solver/sheets';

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

const sheetsForm = (overrides: Partial<SheetsForm> = {}): SheetsForm => ({
  width: '2750',
  height: '1850',
  kerf: '4',
  trim: '',
  panels: [
    { id: 1, width: '700', height: '550', qty: '8', label: ' side ', grain: false },
    { id: 2, width: '700', height: '396', qty: '3', label: '', grain: true },
  ],
  ...overrides,
});

describe('parseSheets', () => {
  it('turns the form into a sheets request; grain means the panel may not turn; empty trim is 0', () => {
    expect(parseSheets(sheetsForm())).toEqual({
      ok: true,
      request: {
        kind: 'sheets',
        sheetWidth: 2750,
        sheetHeight: 1850,
        panels: [
          { width: 700, height: 550, qty: 8, label: 'side', rotate: true },
          { width: 700, height: 396, qty: 3, label: '', rotate: false },
        ],
        kerf: 4,
        trim: 0,
      },
    });
  });

  it('flags every invalid field', () => {
    const parsed = parseSheets(
      sheetsForm({
        width: '0',
        height: '18.5',
        kerf: '',
        trim: '-1',
        panels: [{ id: 7, width: 'x', height: '0', qty: '', label: '', grain: false }],
      }),
    );
    expect(parsed.ok).toBe(false);
    if (parsed.ok) return;
    expect(parsed.error).toBe('errorInvalidSheetNumber');
    expect([...parsed.invalid].sort()).toEqual([
      'panel-7-height',
      'panel-7-qty',
      'panel-7-width',
      'sheetHeight',
      'sheetKerf',
      'sheetWidth',
      'trim',
    ]);
  });

  it('needs at least one panel', () => {
    expect(parseSheets(sheetsForm({ panels: [] }))).toMatchObject({ ok: false, error: 'errorNoPanels' });
  });

  it('accepts every built-in example', () => {
    for (const example of SHEET_EXAMPLES) expect(parseSheets(sheetsExampleForm(example)).ok).toBe(true);
  });
});

describe('sheetPlanToCsv', () => {
  const plan = planSheets(1000, 500, [{ width: 600, height: 400, qty: 1, label: 'top' }], 0, 0);

  it('uses the CLI columns, one row per panel', () => {
    expect(sheetPlanToCsv(plan, translator('en'))).toBe(
      'layout,sheets,x_mm,y_mm,width_mm,height_mm,rotated,label\n1,1,0,0,600,400,no,top\n',
    );
    expect(sheetPlanToCsv(plan, translator('pt-BR')).split('\n')[0]).toBe(
      'plano;chapas;x_mm;y_mm;largura_mm;altura_mm;girada;nome',
    );
  });
});
