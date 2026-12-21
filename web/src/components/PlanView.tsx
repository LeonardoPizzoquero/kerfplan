import { Fragment, type CSSProperties } from 'react';

import { colorsByLength } from '../colors';
import type { Translator } from '../i18n';
import type { PatternUse, Plan } from '../solver/planner';

interface Props {
  plan: Plan;
  /** Changes on every new plan, so the cut-in animation runs once per plan. */
  planId: number;
  ffdBars: number | null;
  kerf: number;
  labels: ReadonlyMap<number, string>;
  tr: Translator;
  onDownload: () => void;
}

/** Tick spacing for the tape: labelled every metre on long bars, every half metre on short ones. */
function tapeSteps(longest: number): { major: number; minor: number } {
  return longest >= 4000 ? { major: 1000, minor: 100 } : { major: 500, minor: 100 };
}

/** A tape-measure ruler spanning the longest bar, so every bar below is read to scale. */
export function Tape({ longest, tr }: { longest: number; tr: Translator }) {
  const { major, minor } = tapeSteps(longest);
  const ticks: number[] = [];
  for (let mm = 0; mm <= longest; mm += minor) ticks.push(mm);
  return (
    <div className="tape" aria-hidden="true">
      {ticks.map((mm) => {
        const isMajor = mm % major === 0;
        const isHalf = !isMajor && mm % (major / 2) === 0;
        return (
          <span
            key={mm}
            className={isMajor ? 'tick tick-major' : isHalf ? 'tick tick-half' : 'tick'}
            style={{ left: `${(100 * mm) / longest}%` }}
          >
            {isMajor && mm > 0 && mm < longest && (
              <span className="tick-label">{tr.t('meters', { value: tr.number(mm / 1000, mm % 1000 ? 1 : 0) })}</span>
            )}
          </span>
        );
      })}
    </div>
  );
}

function BarDrawing({
  pattern,
  longest,
  kerf,
  colors,
  tr,
}: {
  pattern: PatternUse;
  longest: number;
  kerf: number;
  colors: ReadonlyMap<number, string>;
  tr: Translator;
}) {
  const pct = (mm: number): string => `${(100 * mm) / pattern.stockLength}%`;
  const label = tr.t('barAria', {
    count: pattern.count,
    stock: tr.number(pattern.stockLength),
    cuts: pattern.pieces.map((p) => tr.number(p)).join(' + '),
    leftover: tr.number(pattern.leftover),
  });
  return (
    <div className="bar" role="img" aria-label={label} style={{ width: `${(100 * pattern.stockLength) / longest}%` }}>
      {pattern.pieces.map((length, i) => (
        <Fragment key={i}>
          {i > 0 && kerf > 0 && <span className="cut" style={{ width: pct(kerf) }} />}
          <span className="piece" style={{ width: pct(length), background: colors.get(length) }}>
            {length / longest >= 0.085 ? tr.number(length) : ''}
          </span>
        </Fragment>
      ))}
      {pattern.leftover > 0 && (
        <span
          className={pattern.reusable ? 'rest rest-keep' : 'rest rest-scrap'}
          style={{ width: pct(pattern.leftover) }}
        />
      )}
    </div>
  );
}

export function PlanView({ plan, planId, ffdBars, kerf, labels, tr, onDownload }: Props) {
  const { t } = tr;
  const colors = colorsByLength(plan);
  const totalBars = Object.values(plan.barsUsed).reduce((a, b) => a + b, 0);
  const longest = Math.max(...plan.patterns.map((p) => p.stockLength));
  const sizes = Object.entries(plan.barsUsed);

  return (
    <section className="plan" aria-labelledby="plan-title">
      <h2 id="plan-title" className="plan-title">
        {t('resultTitle')}
      </h2>
      <p className="summary">
        {t('summary', { bars: tr.number(totalBars), efficiency: tr.percent(plan.efficiencyPct) })}
      </p>
      {plan.lowerBound !== null && (
        <p className="verdict">
          {totalBars <= plan.lowerBound ? t('optimal') : t('gap', { gap: totalBars - plan.lowerBound })}
        </p>
      )}
      {ffdBars !== null && (
        <p className="comparison">
          {ffdBars > totalBars ? t('comparison', { bars: ffdBars }) : t('comparisonSame', { bars: ffdBars })}
        </p>
      )}

      <dl className="figures">
        {sizes.length > 1 && (
          <div>
            <dt>{t('barsBySize')}</dt>
            <dd>{sizes.map(([name, count]) => `${count} × ${name}`).join(' + ')}</dd>
          </div>
        )}
        {plan.lowerBound !== null && (
          <div>
            <dt>{t('provenMinimum')}</dt>
            <dd>{tr.number(plan.lowerBound)}</dd>
          </div>
        )}
        <div>
          <dt>{t('scrap')}</dt>
          <dd>{tr.mm(plan.scrapMm)}</dd>
        </div>
        <div>
          <dt>{t('reusable')}</dt>
          <dd>{tr.mm(plan.reusableMm)}</dd>
        </div>
        <div>
          <dt>{t('lostToSaw')}</dt>
          <dd>{tr.mm(plan.kerfMm)}</dd>
        </div>
      </dl>

      <div className="plan-tools">
        <ul className="legend">
          {[...colors].map(([length, color]) => (
            <li key={length}>
              <span className="swatch" style={{ background: color }} />
              {labels.get(length) && <b>{labels.get(length)}</b>} {tr.mm(length)}
            </li>
          ))}
          <li>
            <span className="swatch swatch-keep" />
            {t('legendKeep')}
          </li>
          <li>
            <span className="swatch swatch-scrap" />
            {t('legendScrap')}
          </li>
        </ul>
        <div className="actions">
          <button type="button" className="quiet-button" onClick={onDownload}>
            {t('downloadCsv')}
          </button>
          <button type="button" className="quiet-button" onClick={() => window.print()}>
            {t('print')}
          </button>
        </div>
      </div>

      <div className="bench">
        <div className="bench-row">
          <span />
          <Tape longest={longest} tr={tr} />
        </div>
        <ol className="patterns" key={planId}>
          {plan.patterns.map((pattern, i) => (
            <li key={i} className="bench-row pattern" style={{ '--row': i } as CSSProperties}>
              <span className="count">{t('times', { count: pattern.count })}</span>
              <div className="pattern-body">
                <BarDrawing pattern={pattern} longest={longest} kerf={kerf} colors={colors} tr={tr} />
                <p className="cuts">
                  <span>{t('bar', { length: tr.mm(pattern.stockLength) })}:</span>{' '}
                  {pattern.pieces.map((p) => tr.number(p)).join(' + ')}
                  <span className="rest-note">
                    {t('leftover', { length: tr.mm(pattern.leftover) })}
                    {pattern.reusable && <span className="keep-tag">{t('keep')}</span>}
                  </span>
                </p>
              </div>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
