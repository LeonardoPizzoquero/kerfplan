import { type CSSProperties, type RefObject, useEffect, useId, useRef, useState } from 'react';

import { colorsByPanel, panelKey } from '../colors';
import type { Translator } from '../i18n';
import type { Panel, Placement, SheetLayout, SheetPlan } from '../solver/sheets';
import { Tape } from './PlanView';

interface Props {
  plan: SheetPlan;
  /** Changes on every new plan, so the cut-in animation runs once per plan. */
  planId: number;
  /** The panels as ordered, which fixes their colors. */
  panels: readonly Panel[];
  shelfSheets: number;
  tr: Translator;
  onDownload: () => void;
}

const LABEL_PX = 12;
/** Barlow Condensed averages about half an em per character. */
const CHAR_EM = 0.52;
const FALLBACK_WIDTH_PX = 640;

const size = (width: number, height: number): string => `${width}×${height}`;

/** A placement's size as ordered, before any turn. */
const ordered = (p: Placement): [number, number] => (p.rotated ? [p.height, p.width] : [p.width, p.height]);

/** "1 sheet", "4 sheets": the count in the right number. */
const sheetCount = (tr: Translator, count: number): string =>
  tr.t(count === 1 ? 'sheetOne' : 'sheetOther', { count: tr.number(count) });

/** "A 900×550 ×8 + B 900×530 ×8", panels in the order they first appear on the sheet. */
function panelSummary(placements: readonly Placement[]): string {
  const counts = new Map<string, number>();
  for (const p of placements) {
    const name = `${p.label ? `${p.label} ` : ''}${size(...ordered(p))}`;
    counts.set(name, (counts.get(name) ?? 0) + 1);
  }
  return [...counts].map(([name, n]) => (n > 1 ? `${name} ×${n}` : name)).join(' + ');
}

/** The rendered width of an element in px, kept up to date. jsdom has no layout: a fixed guess. */
function useWidth<T extends Element>(): [RefObject<T | null>, number] {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(FALLBACK_WIDTH_PX);
  useEffect(() => {
    const element = ref.current;
    if (!element || typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(([entry]) => {
      if (entry.contentRect.width > 0) setWidth(entry.contentRect.width);
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  return [ref, width];
}

interface Fitted {
  text: string;
  vertical: boolean;
}

/** The first label that fits a box of w × h px, across or along it, or nothing. */
function fitText(options: readonly string[], wPx: number, hPx: number): Fitted | null {
  const length = (text: string) => text.length * CHAR_EM * LABEL_PX + 8;
  for (const text of options) {
    if (length(text) <= wPx && hPx >= LABEL_PX + 4) return { text, vertical: false };
    if (length(text) <= hPx && wPx >= LABEL_PX + 4) return { text, vertical: true };
  }
  return null;
}

/** A panel's label: the name and size, the size alone, or nothing; ↻ when it is turned. */
function panelLabel(p: Placement, wPx: number, hPx: number): Fitted | null {
  const turn = p.rotated ? ' ↻' : '';
  const dims = size(...ordered(p));
  return fitText([...(p.label ? [`${p.label}  ${dims}${turn}`] : []), `${dims}${turn}`], wPx, hPx);
}

function Label({ fit, x, y, font }: { fit: Fitted; x: number; y: number; font: number }) {
  return (
    <text x={x} y={y} fontSize={font} transform={fit.vertical ? `rotate(-90 ${x} ${y})` : undefined}>
      {fit.text}
    </text>
  );
}

function SheetDrawing({
  plan,
  layout,
  colors,
  label,
}: {
  plan: SheetPlan;
  layout: SheetLayout;
  colors: ReadonlyMap<string, string>;
  label: string;
}) {
  const { sheetWidth: sw, sheetHeight: sh, kerf, trim } = plan;
  const [ref, widthPx] = useWidth<SVGSVGElement>();
  const hatchId = useId();
  const scale = widthPx / sw; // px per mm
  const px = (n: number) => n / scale; // n px in mm
  const font = px(LABEL_PX);
  const right = sw - trim;
  const bottom = sh - trim;
  const kerfDrawn = Math.max(kerf, px(1)); // never thinner than a pixel
  const [ow, oh] = layout.largestOffcut;
  const [ox, oy] = layout.largestOffcutAt;
  const offcutFit = fitText([size(ow, oh)], ow * scale, oh * scale);

  return (
    <svg
      ref={ref}
      className="sheet-drawing"
      viewBox={`0 0 ${sw} ${sh}`}
      role="img"
      aria-label={label}
      preserveAspectRatio="xMinYMin meet"
    >
      <defs>
        <pattern id={hatchId} patternUnits="userSpaceOnUse" width={px(6)} height={px(6)} patternTransform="rotate(45)">
          <rect width={px(6)} height={px(6)} fill="var(--steel-light)" />
          <rect width={px(1)} height={px(6)} fill="var(--graphite)" opacity="0.55" />
        </pattern>
      </defs>
      <rect className="sheet-trim" width={sw} height={sh} fill={trim > 0 ? `url(#${hatchId})` : 'var(--steel)'} />
      <rect className="sheet-usable" x={trim} y={trim} width={sw - 2 * trim} height={sh - 2 * trim} />
      {kerf > 0 &&
        layout.placements.map((p, i) => {
          const endX = p.x + p.width;
          const endY = p.y + p.height;
          const stripW = Math.min(endX + kerfDrawn, right) - endX;
          const stripH = Math.min(endY + kerfDrawn, bottom) - endY;
          return (
            <g key={i} className="sheet-kerf">
              {stripW > 0 && (
                <rect x={endX} y={p.y} width={stripW} height={Math.min(p.height + kerfDrawn, bottom - p.y)} />
              )}
              {stripH > 0 && (
                <rect x={p.x} y={endY} width={Math.min(p.width + kerfDrawn, right - p.x)} height={stripH} />
              )}
            </g>
          );
        })}
      {layout.placements.map((p, i) => {
        const fit = panelLabel(p, p.width * scale, p.height * scale);
        return (
          <g key={i} className="sheet-piece">
            <rect
              className="sheet-panel"
              x={p.x}
              y={p.y}
              width={p.width}
              height={p.height}
              fill={colors.get(panelKey(...ordered(p), p.label))}
            />
            {fit && <Label fit={fit} x={p.x + p.width / 2} y={p.y + p.height / 2} font={font} />}
          </g>
        );
      })}
      {ow > 0 && oh > 0 && (
        <g className="sheet-offcut">
          <rect x={ox} y={oy} width={ow} height={oh} />
          {offcutFit && <Label fit={offcutFit} x={ox + ow / 2} y={oy + oh / 2} font={font} />}
        </g>
      )}
    </svg>
  );
}

const squareMeters = (tr: Translator, mm2: number): string =>
  tr.t('squareMeters', { value: tr.number(mm2 / 1_000_000, 2) });

export function SheetPlanView({ plan, planId, panels, shelfSheets, tr, onDownload }: Props) {
  const { t } = tr;
  const colors = colorsByPanel(panels);
  const sheetSize = size(plan.sheetWidth, plan.sheetHeight);
  const waste = plan.sheetsUsed * plan.sheetWidth * plan.sheetHeight - plan.piecesArea;
  const kinds = [...new Map(panels.map((p) => [panelKey(p.width, p.height, p.label ?? ''), p])).values()];
  const anyTurned = plan.layouts.some((l) => l.placements.some((p) => p.rotated));
  // Tall sheets would fill a phone screen several times over: cap their width.
  const bench = { '--sheet-width': `${Math.min(100, (75 * plan.sheetWidth) / plan.sheetHeight)}%` } as CSSProperties;
  const offcutText = (layout: SheetLayout) => {
    const [w, h] = layout.largestOffcut;
    return w && h ? t('largestOffcut', { size: size(w, h) }) : t('noOffcut');
  };

  return (
    <section className="plan" aria-labelledby="plan-title">
      <h2 id="plan-title" className="plan-title">
        {t('resultTitle')}
      </h2>
      <p className="summary">
        {t('sheetsSummary', {
          sheets: sheetCount(tr, plan.sheetsUsed),
          size: sheetSize,
          efficiency: tr.percent(plan.efficiencyPct),
        })}
      </p>
      <p className="verdict">
        {plan.sheetsUsed <= plan.lowerBound
          ? t('sheetsOptimal')
          : t('sheetsGap', { sheets: sheetCount(tr, plan.sheetsUsed - plan.lowerBound) })}
      </p>
      <p className="comparison">
        {shelfSheets > plan.sheetsUsed
          ? t('shelfComparison', { sheets: sheetCount(tr, shelfSheets) })
          : t('shelfComparisonSame', { sheets: sheetCount(tr, shelfSheets) })}
      </p>

      <dl className="figures">
        <div>
          <dt>{t('provenMinimum')}</dt>
          <dd>{tr.number(plan.lowerBound)}</dd>
        </div>
        <div>
          <dt>{t('panelsArea')}</dt>
          <dd>{squareMeters(tr, plan.piecesArea)}</dd>
        </div>
        <div>
          <dt>{t('wasteArea')}</dt>
          <dd>{squareMeters(tr, waste)}</dd>
        </div>
      </dl>

      <div className="plan-tools">
        <ul className="legend">
          {kinds.map((p) => (
            <li key={panelKey(p.width, p.height, p.label ?? '')}>
              <span className="swatch" style={{ background: colors.get(panelKey(p.width, p.height, p.label ?? '')) }} />
              {p.label && <b>{p.label}</b>} {size(p.width, p.height)}
            </li>
          ))}
          {anyTurned && (
            <li>
              <span className="swatch-symbol" aria-hidden="true">
                ↻
              </span>
              {t('legendTurned')}
            </li>
          )}
          <li>
            <span className="swatch swatch-offcut" />
            {t('legendOffcut')}
          </li>
          {plan.trim > 0 && (
            <li>
              <span className="swatch swatch-scrap" />
              {t('legendTrim')}
            </li>
          )}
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

      <div className="bench sheet-bench" style={bench}>
        <div className="bench-row">
          <span />
          <div className="sheet-frame">
            <Tape longest={plan.sheetWidth} tr={tr} />
          </div>
        </div>
        <ol className="patterns" key={planId}>
          {plan.layouts.map((layout, i) => {
            const summary = panelSummary(layout.placements);
            const label = t('sheetAria', {
              count: layout.count,
              size: sheetSize,
              panels: summary,
              offcut: offcutText(layout),
            });
            return (
              <li key={i} className="bench-row pattern sheet-layout" style={{ '--row': i } as CSSProperties}>
                <span className="count">{t('times', { count: layout.count })}</span>
                <div className="pattern-body">
                  <div className="sheet-frame">
                    <SheetDrawing plan={plan} layout={layout} colors={colors} label={label} />
                  </div>
                  <p className="cuts">
                    <span>{t('layoutTitle', { number: i + 1 })}:</span> {summary}
                    <span className="rest-note">{offcutText(layout)}</span>
                  </p>
                  <table className="positions">
                    <caption>{t('positionsCaption', { number: i + 1, sheets: sheetCount(tr, layout.count) })}</caption>
                    <thead>
                      <tr>
                        <th>{t('colX')}</th>
                        <th>{t('colY')}</th>
                        <th>{t('panelWidth')}</th>
                        <th>{t('panelHeight')}</th>
                        <th>{t('colTurned')}</th>
                        <th>{t('label')}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {layout.placements.map((p, j) => (
                        <tr key={j}>
                          <td>{p.x}</td>
                          <td>{p.y}</td>
                          <td>{p.width}</td>
                          <td>{p.height}</td>
                          <td>{p.rotated ? t('yes') : ''}</td>
                          <td>{p.label}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </li>
            );
          })}
        </ol>
      </div>
    </section>
  );
}
