"""Benchmark for 2D sheet cutting: sheets above the proven lower bound on generated orders.

    python benchmarks/sheets.py            # full table, about two minutes
    python benchmarks/sheets.py --quick    # a few orders per family

Baseline: shelf packing (First Fit Decreasing Height), the level-by-level method simple
cutting tools use: panels sorted by height fill rows left to right, a new row when the
width runs out, a new sheet when the height does. It is guillotine by construction.
"""

from __future__ import annotations

import argparse
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from kerfplan.sheets import Panel, lower_bound_sheets, plan_sheets

SHEET = (2750, 1850)  # the most common MDF sheet in Brazil
KERF, TRIM = 4, 10


def shelf_ffdh(
    panels: list[Panel], sheet: tuple[int, int] = SHEET, kerf: int = KERF, trim: int = TRIM
) -> int:
    """Sheets used by First Fit Decreasing Height (rotating a panel only to make it lie flat).

    The web app ports this baseline to compare against; `web/scripts/parity_fixtures.py` checks it."""
    width, height = sheet[0] - 2 * trim + kerf, sheet[1] - 2 * trim + kerf
    items = []
    for p in panels:
        w, h = p.width + kerf, p.height + kerf
        if p.rotate and (h > w or w > width):
            w, h = h, w
        items += [(w, h)] * p.qty
    items.sort(key=lambda item: (-item[1], -item[0]))
    sheets: list[list[list[int]]] = []  # sheet -> shelves [shelf height, used width]
    for w, h in items:
        placed = False
        for shelves in sheets:
            for shelf in shelves:
                if h <= shelf[0] and shelf[1] + w <= width:
                    shelf[1] += w
                    placed = True
                    break
            if not placed and sum(s[0] for s in shelves) + h <= height:
                shelves.append([h, w])
                placed = True
            if placed:
                break
        if not placed:
            sheets.append([[h, w]])
    return len(sheets)


def cabinets(rng: random.Random) -> list[Panel]:
    """Kitchen modules: sides, base and shelves, doors with grain, drawer fronts."""
    panels = []
    for _ in range(rng.randint(3, 8)):
        w = rng.choice([400, 450, 500, 600, 700, 800, 900])
        depth = rng.choice([350, 560])
        panels += [Panel(720, depth, 2, "side"), Panel(w - 36, depth, rng.randint(2, 3), "base")]
        if rng.random() < 0.6:
            panels.append(Panel(716, w // 2 - 3, 2, "door", rotate=False))
        else:
            panels.append(Panel(w - 4, rng.choice([140, 180, 240]), rng.randint(2, 4), "front", rotate=False))
    return panels


def mixed(rng: random.Random) -> list[Panel]:
    return [
        Panel(rng.randint(100, 1200), rng.randint(100, 800), rng.randint(1, 6))
        for _ in range(rng.randint(4, 12))
    ]


def strips(rng: random.Random) -> list[Panel]:
    """Long narrow parts: skirting, shelves, edging strips."""
    return [
        Panel(rng.randint(1400, 2700), rng.randint(80, 300), rng.randint(2, 10))
        for _ in range(rng.randint(3, 7))
    ]


def large(rng: random.Random) -> list[Panel]:
    return [
        Panel(rng.randint(700, 1700), rng.randint(500, 1200), rng.randint(1, 4))
        for _ in range(rng.randint(3, 8))
    ]


FAMILIES = {"cabinets": cabinets, "mixed": mixed, "strips": strips, "large": large}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="3 orders per family instead of 10")
    args = parser.parse_args()
    per_family = 3 if args.quick else 10
    totals = {"bound": 0, "shelf": 0, "portfolio": 0, "best": 0}
    rows = []
    started = time.perf_counter()
    for name, family in FAMILIES.items():
        rng = random.Random(f"kerfplan-sheets-{name}")
        sums = dict.fromkeys(totals, 0)
        for _ in range(per_family):
            panels = family(rng)
            bound = lower_bound_sheets(*SHEET, panels, kerf=KERF, trim=TRIM)
            sums["bound"] += bound
            sums["shelf"] += shelf_ffdh(panels) - bound
            sums["portfolio"] += (
                plan_sheets(*SHEET, panels, kerf=KERF, trim=TRIM, budget_s=0).sheets_used - bound
            )
            sums["best"] += plan_sheets(*SHEET, panels, kerf=KERF, trim=TRIM, budget_s=2).sheets_used - bound
        rows.append((name, sums))
        for key in totals:
            totals[key] += sums[key]
    print(f"Sheets above the proven lower bound, {per_family} orders per family, {SHEET[0]}x{SHEET[1]} mm,")
    print(f"kerf {KERF} mm, trim {TRIM} mm. Lower is better; 0 means every plan is optimal.\n")
    header = (
        "| solver | " + " | ".join(f"{name} (bound {sums['bound']})" for name, sums in rows) + " | total |"
    )
    print(header)
    print("|" + "---|" * (len(rows) + 2))
    for key, title in (
        ("shelf", "shelf FFDH (simple tools)"),
        ("portfolio", "`portfolio` (guillotine heuristics)"),
        ("best", "`best` (portfolio + local search)"),
    ):
        cells = " | ".join(str(sums[key]) for _, sums in rows)
        print(f"| {title} | {cells} | **{totals[key]}** |")
    print(f"\n({time.perf_counter() - started:.0f} s)")


if __name__ == "__main__":
    main()
