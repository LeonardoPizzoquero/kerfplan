import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from 'react';

import { OrderEditor } from './components/OrderEditor';
import { PlanView } from './components/PlanView';
import { LANGUAGES, type Language, type MessageKey, detectLanguage, translator } from './i18n';
import { EXAMPLES, type OrderForm, type SolveRequest, exampleForm, parseOrder, planToCsv } from './order';
import { type SolveReply, solve } from './solver/solve';

const REPO = 'https://github.com/LeonardoPizzoquero/kerfplan';
const AUTHOR = 'https://www.leonardopizzoquero.dev';
const LANGUAGE_KEY = 'kerfplan-language';

/** Sends requests to a Web Worker, or solves inline where workers do not exist (tests). */
function useSolver(): (request: SolveRequest) => Promise<SolveReply> {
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
  return useCallback((request: SolveRequest) => {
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

interface Result {
  id: number;
  reply: Extract<SolveReply, { ok: true }>;
  request: SolveRequest;
}

export default function App() {
  const [language, setLanguage] = useState<Language>(initialLanguage);
  const tr = useMemo(() => translator(language), [language]);
  const { t } = tr;
  const [form, setForm] = useState<OrderForm>(() => exampleForm(EXAMPLES[0]));
  const [invalid, setInvalid] = useState<ReadonlySet<string>>(new Set());
  const [error, setError] = useState<{ key: MessageKey; params: Record<string, string | number> } | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const latest = useRef(0);
  const runSolver = useSolver();

  useEffect(() => {
    document.documentElement.lang = language;
    localStorage.setItem(LANGUAGE_KEY, language);
  }, [language]);

  const calculate = useCallback(
    async (current: OrderForm) => {
      const parsed = parseOrder(current);
      setInvalid(parsed.ok ? new Set() : parsed.invalid);
      if (!parsed.ok) {
        setError({ key: parsed.error, params: {} });
        return;
      }
      const run = ++latest.current;
      setBusy(true);
      const reply = await runSolver(parsed.request);
      if (run !== latest.current) return; // a newer request superseded this one
      setBusy(false);
      if (reply.ok) {
        setError(null);
        setResult({ id: run, reply, request: parsed.request });
      } else {
        const key = `error${reply.code[0].toUpperCase()}${reply.code.slice(1)}` as MessageKey;
        setError({ key, params: reply.params });
      }
    },
    [runSolver],
  );

  // Solve the first example on load; later runs follow user actions.
  const initialForm = useRef(form);
  useEffect(() => {
    void calculate(initialForm.current);
  }, [calculate]);

  const loadExample = (index: number) => {
    const next = exampleForm(EXAMPLES[index]);
    setForm(next);
    void calculate(next);
  };

  const labels = useMemo(() => {
    const map = new Map<number, string>();
    for (const piece of result?.request.pieces ?? []) {
      if (piece.label && !map.has(piece.length)) map.set(piece.length, piece.label);
    }
    return map;
  }, [result]);

  const download = () => {
    if (!result) return;
    const blob = new Blob([planToCsv(result.reply.plan, tr)], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'kerfplan.csv';
    link.click();
    URL.revokeObjectURL(url);
  };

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
            void calculate(form);
          }}
        >
          <p className="intro">{t('intro')}</p>
          <p className="examples">
            {t('examples')}{' '}
            {EXAMPLES.map((example, i) => (
              <Fragment key={example.key}>
                {i > 0 && ', '}
                <button type="button" className="text-button" onClick={() => loadExample(i)}>
                  {t(example.key)}
                </button>
              </Fragment>
            ))}
          </p>
          <OrderEditor form={form} invalid={invalid} tr={tr} onChange={setForm} />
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
          {result ? (
            <PlanView
              plan={result.reply.plan}
              planId={result.id}
              ffdBars={result.reply.ffdBars}
              kerf={result.request.kerf}
              labels={labels}
              tr={tr}
              onDownload={download}
            />
          ) : (
            <p className="empty">{t('emptyResult')}</p>
          )}
        </div>
      </main>

      <footer className="colophon">
        <p>
          {t('footerLibrary')} <code>pip install "kerfplan[mcp] @ git+{REPO}"</code>
        </p>
        <p>
          {t('footerBy')} <a href={AUTHOR}>Leonardo Pizzoquero</a>. {t('license')}
        </p>
      </footer>
    </div>
  );
}
