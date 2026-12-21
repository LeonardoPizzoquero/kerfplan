import type { Plan } from './solver/planner';

/**
 * RAL paint colors, as used to mark bar ends in a steel yard: gentian blue, mint green, traffic
 * red, signal violet, nut brown, water blue, anthracite. Cycled when an order has more lengths.
 */
const PALETTE = ['#0E4C92', '#20603D', '#C1121C', '#6C4675', '#5B3A29', '#0E6B6B', '#383E42'];

/** One color per piece length, longest first. */
export function colorsByLength(plan: Plan): Map<number, string> {
  const lengths = [...new Set(plan.patterns.flatMap((p) => p.pieces))].sort((a, b) => b - a);
  return new Map(lengths.map((length, i) => [length, PALETTE[i % PALETTE.length]]));
}

/** The key of a panel kind: its size as ordered (before any turn) and its name. */
export const panelKey = (width: number, height: number, label: string): string => `${width}×${height}|${label}`;

/** One color per panel kind, in the order the panels were entered. */
export function colorsByPanel(
  panels: ReadonlyArray<{ width: number; height: number; label?: string }>,
): Map<string, string> {
  const colors = new Map<string, string>();
  for (const panel of panels) {
    const key = panelKey(panel.width, panel.height, panel.label ?? '');
    if (!colors.has(key)) colors.set(key, PALETTE[colors.size % PALETTE.length]);
  }
  return colors;
}
