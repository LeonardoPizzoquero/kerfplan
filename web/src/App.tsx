import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from 'react';

import { OrderEditor } from './components/OrderEditor';
import { PlanView } from './components/PlanView';
import { SheetPlanView } from './components/SheetPlanView';
import { SheetsEditor } from './components/SheetsEditor';
import { LANGUAGES, type Language, type MessageKey, detectLanguage, translator } from './i18n';
import {
  EXAMPLES,
  type Mode,
  type OrderForm,
  SHEET_EXAMPLES,
  type SheetsForm,
  type SheetsRequest,
  type SolveRequest,
  exampleForm,
  parseOrder,
  parseSheets,
  planToCsv,
  sheetPlanToCsv,
  sheetsExampleForm,
} from './order';
import { type SolveReply, solve } from './solver/solve';

const REPO = 'https://github.com/LeonardoPizzoquero/kerfplan';
const AUTHOR = 'https://www.leonardopizzoquero.dev';
const LANGUAGE_KEY = 'kerfplan-language';

/** Sends requests to a Web Worker, or solves inline where workers do not exist (tests). */
function useSolver(): (request: SolveRequest | SheetsRequest) => Promise<SolveReply> {
  const worker = useRef<Worker | null>(null);
  const waiting = useRef(new Map<number, (reply: SolveReply) => void>());
  const counter = useRef(0);
  useEffect(() => {
    if (typeof Worker === 'undefined') return;
    const w = new Worker(new URL('./solver/worker.ts', import.meta.url), { type: 'module' });
    w.onmessage = (event: MessageEvent<SolveReply>) => {
      waiting.current.get(event.data.id)?.(event.data);
      waiting.current.delete(event.data.id);
    };
    worker.current = w;
    return () => {
      w.terminate();
      worker.current = null;
    };
  }, []);
  return useCallback((request: SolveRequest | SheetsRequest) => {
    const id = ++counter.current;
    if (!worker.current) return Promise.resolve(solve({ id, request }));
    return new Promise((resolve) => {
      waiting.current.set(id, resolve);
      worker.current?.postMessage({ id, request });
    });
  }, []);
}

function initialLanguage(): Language {
  const saved = localStorage.getItem(LANGUAGE_KEY);
  if (saved && (LANGUAGES as readonly string[]).includes(saved)) return saved as Language;
  return detectLanguage(navigator.languages ?? [navigator.language]);
}

type Result =
  | { kind: 'bars'; id: number; reply: Extract<SolveReply, { kind: 'bars' }>; request: SolveRequest }
  | { kind: 'sheets'; id: number; reply: Extract<SolveReply, { kind: 'sheets' }>; request: SheetsRequest };

type Problem = { key: MessageKey; params: Record<string, string | number> };

/** What each mode shows: its own fields to highlight, error, last plan and progress. */
interface ModeState {
  invalid: ReadonlySet<string>;
  error: Problem | null;
  result: Result | null;
  busy: boolean;
}

const IDLE: ModeState = { invalid: new Set(), error: null, result: null, busy: false };
const MODES: Mode[] = ['bars', 'sheets'];

function download(text: string, filename: string): void {
  const blob = new Blob([text], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export default function App() {
  const [language, setLanguage] = useState<Language>(initialLanguage);
  const tr = useMemo(() => translator(language), [language]);
  const { t } = tr;
  const [mode, setMode] = useState<Mode>('bars');
  const [form, setForm] = useState<OrderForm>(() => exampleForm(EXAMPLES[0]));
  const [sheetsForm, setSheetsForm] = useState<SheetsForm>(() => sheetsExampleForm(SHEET_EXAMPLES[0]));
  const [states, setStates] = useState<Record<Mode, ModeState>>({ bars: IDLE, sheets: IDLE });
  const { invalid, error, result, busy } = states[mode];
  const counter = useRef(0);
  const latest = useRef<Record<Mode, number>>({ bars: 0, sheets: 0 });
  const runSolver = useSolver();
  const patch = useCallback(
    (target: Mode, change: Partial<ModeState>) =>
      setStates((current) => ({ ...current, [target]: { ...current[target], ...change } })),
    [],
  );

  useEffect(() => {
    document.documentElement.lang = language;
    localStorage.setItem(LANGUAGE_KEY, language);
  }, [language]);

  const run = useCallback(
    async (target: Mode, request: SolveRequest | SheetsRequest) => {
      const id = ++counter.current;
      latest.current[target] = id;
      patch(target, { invalid: new Set(), busy: true });
      const reply = await runSolver(request);
      if (id !== latest.current[target]) return; // a newer request superseded this one
      if (!reply.ok) {
        const key = `error${reply.code[0].toUpperCase()}${reply.code.slice(1)}` as MessageKey;
        patch(target, { busy: false, error: { key, params: reply.params } });
      } else if (reply.kind === 'bars') {
        patch(target, {
          busy: false,
          error: null,
          result: { kind: 'bars', id, reply, request: request as SolveRequest },
        });
      } else {
        patch(target, {
          busy: false,
          error: null,
          result: { kind: 'sheets', id, reply, request: request as SheetsRequest },
        });
      }
    },
    [runSolver, patch],
  );

  const calculate = useCallback(
    async (current: OrderForm) => {
      const parsed = parseOrder(current);
      if (!parsed.ok) {
        patch('bars', { invalid: parsed.invalid, error: { key: parsed.error, params: {} } });
        return;
      }
      await run('bars', parsed.request);
    },
    [run, patch],
  );

  const calculateSheets = useCallback(
    async (current: SheetsForm) => {
      const parsed = parseSheets(current);
      if (!parsed.ok) {
        patch('sheets', { invalid: parsed.invalid, error: { key: parsed.error, params: {} } });
        return;
      }
      await run('sheets', parsed.request);
    },
    [run, patch],
  );

  // Solve the first example on load; later runs follow user actions.
  const initialForm = useRef(form);
  useEffect(() => {
    void calculate(initialForm.current);
  }, [calculate]);

  const loadExample = (index: number) => {
    if (mode === 'sheets') {
      const next = sheetsExampleForm(SHEET_EXAMPLES[index]);
      setSheetsForm(next);
      void calculateSheets(next);
      return;
    }
    const next = exampleForm(EXAMPLES[index]);
    setForm(next);
    void calculate(next);
  };

  // The sheets plan is solved the first time its mode opens.
  const switchMode = (next: Mode) => {
    setMode(next);
    if (next === 'sheets' && !states.sheets.result && !states.sheets.busy && !states.sheets.error) {
      void calculateSheets(sheetsForm);
    }
  };

  const labels = useMemo(() => {
    const map = new Map<number, string>();
    if (result?.kind !== 'bars') return map;
    for (const piece of result.request.pieces) {
      if (piece.label && !map.has(piece.length)) map.set(piece.length, piece.label);
    }
    return map;
  }, [result]);

  const examples = mode === 'sheets' ? SHEET_EXAMPLES : EXAMPLES;

  return (
    <div className="page">
      <header className="masthead">
        <div>
          <h1 className="wordmark">
            kerf
            <span className="wordmark-cut" aria-hidden="true" />
            plan
          </h1>
          <p className="tagline">{t('tagline')}</p>
        </div>
        <nav className="masthead-nav">
          <div className="language" role="group" aria-label={t('language')}>
            {LANGUAGES.map((lang) => (
              <button key={lang} type="button" aria-pressed={lang === language} onClick={() => setLanguage(lang)}>
                {lang === 'en' ? 'EN' : 'PT'}
              </button>
            ))}
          </div>
          <a href={REPO}>{t('source')}</a>
        </nav>
      </header>

      <main className="workbench">
        <form
          className="order"
          onSubmit={(event) => {
            event.preventDefault();
            if (mode === 'sheets') void calculateSheets(sheetsForm);
            else void calculate(form);
          }}
        >
          <div className="mode-switch" role="group" aria-label={t('modeLabel')}>
            {MODES.map((m) => (
              <button key={m} type="button" aria-pressed={m === mode} onClick={() => switchMode(m)}>
                {t(m === 'bars' ? 'modeBars' : 'modeSheets')}
              </button>
            ))}
          </div>
          <p className="intro">{t(mode === 'sheets' ? 'sheetsIntro' : 'intro')}</p>
          <p className="examples">
            {t('examples')}{' '}
            {examples.map((example, i) => (
              <Fragment key={example.key}>
                {i > 0 && ', '}
                <button type="button" className="text-button" onClick={() => loadExample(i)}>
                  {t(example.key)}
                </button>
              </Fragment>
            ))}
          </p>
          {mode === 'sheets' ? (
            <SheetsEditor form={sheetsForm} invalid={invalid} tr={tr} onChange={setSheetsForm} />
          ) : (
            <OrderEditor form={form} invalid={invalid} tr={tr} onChange={setForm} />
          )}
          <button type="submit" className="calculate" disabled={busy}>
            {busy ? t('calculating') : t('calculate')}
          </button>
          {error && (
            <p className="error" role="alert">
              {t(error.key, error.params)}
            </p>
          )}
        </form>

        <div className="result" aria-live="polite" aria-busy={busy}>
          {result?.kind === 'sheets' ? (
            <SheetPlanView
              plan={result.reply.plan}
              planId={result.id}
              panels={result.request.panels}
              shelfSheets={result.reply.shelfSheets}
              tr={tr}
              onDownload={() => download(sheetPlanToCsv(result.reply.plan, tr), 'kerfplan-sheets.csv')}
            />
          ) : result?.kind === 'bars' ? (
            <PlanView
              plan={result.reply.plan}
              planId={result.id}
              ffdBars={result.reply.ffdBars}
              kerf={result.request.kerf}
              labels={labels}
              tr={tr}
              onDownload={() => download(planToCsv(result.reply.plan, tr), 'kerfplan.csv')}
            />
          ) : (
            <p className="empty">{t('emptyResult')}</p>
          )}
        </div>
      </main>

      <footer className="colophon">
        <p>
          {t('footerLibrary')} <code>pip install kerfplan</code>
        </p>
        <p>
          {t('footerBy')} <a href={AUTHOR}>Leonardo Pizzoquero</a>. {t('license')}{' '}
          <a href={`${AUTHOR}/${language === 'pt-BR' ? 'pt-br' : 'en'}/privacy`}>{t('privacy')}</a>
        </p>
      </footer>
    </div>
  );
}
