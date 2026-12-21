"""2D sheet cutting: rectangular panels from rectangular sheets (MDF, plywood, steel, glass).

Shop-floor rules: guillotine cuts only (every cut crosses the whole piece being cut, as on a
panel saw), saw kerf, edge trim, and panels whose grain fixes their orientation.

Kerf model, as in 1D: every panel consumes its size plus one kerf in each direction, and the
usable area of a sheet offers its size plus one kerf. Two panels side by side therefore keep
a kerf between them, and a panel can touch the trimmed edge.
"""

from __future__ import annotations

import math
import random
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from typing import Any

Rect = tuple[int, int, int, int]  # x, y, width, height

FITS = ("area", "short-side", "long-side")
SPLITS = ("short-leftover", "long-leftover", "min-area", "max-area")
ORDERS = ("area", "max-side", "perimeter", "height", "width")
MAX_STALE = 300


@dataclass(frozen=True)
class Panel:
    """A panel the order needs: ``qty`` panels of ``width`` × ``height`` mm."""

    width: int
    height: int
    qty: int
    label: str = ""
    rotate: bool = True  # False when the grain (or a pattern) fixes the orientation


@dataclass(frozen=True)
class Placement:
    """A panel on a sheet. Coordinates are in mm from the sheet's corner, trim included."""

    x: int
    y: int
    width: int  # as placed, after any rotation
    height: int
    rotated: bool
    label: str


@dataclass
class SheetLayout:
    """One way of cutting a sheet, and how many sheets are cut that way."""

    placements: list[Placement]
    count: int
    pieces_area: int
    waste_area: int
    largest_offcut: tuple[int, int]  # the biggest leftover rectangle, ready to cut (w, h)


@dataclass
class SheetPlan:
    sheet_width: int
    sheet_height: int
    kerf: int
    trim: int
    layouts: list[SheetLayout]
    sheets_used: int
    lower_bound: int
    pieces_area: int
    efficiency_pct: float
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class _Item:
    index: int  # position in the expanded order, which fixes ties
    width: int  # inflated by the kerf
    height: int
    rotate: bool


@dataclass
class _Sheet:
    free: list[Rect] = field(default_factory=list)
    placed: list[tuple[int, int, int, int, int, bool]] = field(
        default_factory=list
    )  # x, y, w, h, item, rotated
    used: int = 0  # inflated area of the panels on it


def _orientations(item: _Item) -> list[tuple[int, int, bool]]:
    shapes = [(item.width, item.height, False)]
    if item.rotate and item.width != item.height:
        shapes.append((item.height, item.width, True))
    return shapes


def _score(fit: str, free_w: int, free_h: int, w: int, h: int) -> tuple[int, int]:
    dw, dh = free_w - w, free_h - h
    if fit == "area":
        return free_w * free_h - w * h, min(dw, dh)
    if fit == "short-side":
        return min(dw, dh), max(dw, dh)
    return max(dw, dh), min(dw, dh)


def _split(rule: str, free: Rect, w: int, h: int) -> list[Rect]:
    """Guillotine split of a free rectangle after placing w × h in its corner."""
    x, y, fw, fh = free
    dw, dh = fw - w, fh - h
    if rule == "short-leftover":
        horizontal = dw < dh
    elif rule == "long-leftover":
        horizontal = dw >= dh
    else:
        largest_h = max(fw * dh, dw * h)  # horizontal cut: full-width strip below
        largest_v = max(dw * fh, w * dh)  # vertical cut: full-height strip to the right
        horizontal = largest_h >= largest_v if rule == "max-area" else largest_h < largest_v
    parts = [(x, y + h, fw, dh), (x + w, y, dw, h)] if horizontal else [(x + w, y, dw, fh), (x, y + h, w, dh)]
    return [p for p in parts if p[2] > 0 and p[3] > 0]


def _pack(items: Sequence[_Item], width: int, height: int, fit: str, split: str) -> list[_Sheet]:
    """Global best fit over every open sheet; a new sheet only when nothing fits."""
    sheets: list[_Sheet] = []
    for item in items:
        best: tuple[tuple[tuple[int, int], int, int, bool], int, int, int, int, bool] | None = None
        for s, sheet in enumerate(sheets):
            for f, (_, _, fw, fh) in enumerate(sheet.free):
                for w, h, rotated in _orientations(item):
                    if w <= fw and h <= fh:
                        key = (_score(fit, fw, fh, w, h), s, f, rotated)
                        if best is None or key < best[0]:
                            best = (key, s, f, w, h, rotated)
        if best is None:
            sheets.append(_Sheet(free=[(0, 0, width, height)]))
            s = len(sheets) - 1
            shapes = [(w, h, r) for w, h, r in _orientations(item) if w <= width and h <= height]
            w, h, rotated = min(shapes, key=lambda o: (_score(fit, width, height, o[0], o[1]), o[2]))
            best = (((0, 0), s, 0, rotated), s, 0, w, h, rotated)
        _, s, f, w, h, rotated = best
        sheet = sheets[s]
        free = sheet.free.pop(f)
        sheet.placed.append((free[0], free[1], w, h, item.index, rotated))
        sheet.used += w * h
        sheet.free.extend(_split(split, free, w, h))
    return sheets


def _ordered(items: Sequence[_Item], order: str) -> list[_Item]:
    def key(item: _Item) -> tuple[int, int]:
        w, h = item.width, item.height
        value = {
            "area": w * h,
            "max-side": max(w, h),
            "perimeter": w + h,
            "height": h,
            "width": w,
        }[order]
        return -value, item.index

    return sorted(items, key=key)


def _plan_key(sheets: Sequence[_Sheet]) -> tuple[int, int]:
    """Fewest sheets first; among equals, the emptiest possible last sheet (most reusable)."""
    return len(sheets), min((s.used for s in sheets), default=0)


def _portfolio(items: Sequence[_Item], width: int, height: int) -> list[_Sheet]:
    best: list[_Sheet] | None = None
    for order in ORDERS:
        ordered = _ordered(items, order)
        for fit in FITS:
            for split in SPLITS:
                sheets = _pack(ordered, width, height, fit, split)
                if best is None or _plan_key(sheets) < _plan_key(best):
                    best = sheets
    return best or []


def _improve(
    sheets: list[_Sheet], items: Sequence[_Item], width: int, height: int, *, budget_s: float, seed: int
) -> list[_Sheet]:
    """Local search: repack the emptiest sheet together with one or two others. Fewer
    sheets is a win; the same number with an emptier weakest sheet is kept as a step."""
    rng = random.Random(seed)
    plan = list(sheets)
    deadline = time.perf_counter() + budget_s
    stale = 0
    while len(plan) > 1 and time.perf_counter() < deadline and stale < MAX_STALE:
        plan.sort(key=lambda s: s.used)
        emptiest = 0 if rng.random() < 0.7 else rng.randrange(min(4, len(plan)))
        others = [i for i in range(len(plan)) if i != emptiest]
        picked = [emptiest, *rng.sample(others, min(2, len(others)))]
        pool = [items[p[4]] for i in picked for p in plan[i].placed]
        order = ORDERS[rng.randrange(len(ORDERS))]
        fit = FITS[rng.randrange(len(FITS))]
        split = SPLITS[rng.randrange(len(SPLITS))]
        repacked = _pack(_ordered(pool, order), width, height, fit, split)
        fewer = len(repacked) < len(picked)
        lighter = len(repacked) == len(picked) and min(s.used for s in repacked) < plan[emptiest].used
        if not (fewer or lighter):
            stale += 1
            continue
        for i in sorted(picked, reverse=True):
            plan.pop(i)
        plan.extend(repacked)
        stale = 0 if fewer else stale + 1
    return plan


def lower_bound_sheets(
    sheet_width: int, sheet_height: int, panels: Sequence[Panel], kerf: int = 0, trim: int = 0
) -> int:
    """Proven minimum number of sheets: max(area bound, panels that can never share a sheet).

    Two panels that are wider than half the sheet and taller than half the sheet, in every
    orientation they may take, overlap wherever they go, so each needs a sheet of its own."""
    width, height = sheet_width - 2 * trim + kerf, sheet_height - 2 * trim + kerf
    area = 0
    big = 0
    for panel in panels:
        w, h = panel.width + kerf, panel.height + kerf
        area += w * h * panel.qty
        shapes = [(w, h), (h, w)] if panel.rotate else [(w, h)]
        fitting = [(a, b) for a, b in shapes if a <= width and b <= height]
        if fitting and all(2 * a > width and 2 * b > height for a, b in fitting):
            big += panel.qty
    return max(math.ceil(area / (width * height)) if area else 0, big)


def _guillotine_split(boxes: Sequence[Rect], region: Rect, axis: int) -> tuple[Rect, Rect, int] | None:
    """A straight cut across the region along ``axis`` (0 = vertical, 1 = horizontal) that
    crosses no box and leaves boxes on both sides: (first part, second part, cut position)."""
    lo, hi = region[axis], region[axis] + region[axis + 2]
    for cut in sorted({b[axis] + b[axis + 2] for b in boxes}):
        if not lo < cut < hi or any(b[axis] < cut < b[axis] + b[axis + 2] for b in boxes):
            continue
        if not any(b[axis] >= cut for b in boxes):
            continue
        x, y, w, h = region
        if axis == 0:
            return (x, y, cut - x, h), (cut, y, x + w - cut, h), cut
        return (x, y, w, cut - y), (x, cut, w, y + h - cut), cut
    return None


def is_guillotine(boxes: Sequence[Rect], region: Rect) -> bool:
    """True if straight cuts across the whole piece being cut can separate every box."""
    if len(boxes) <= 1:
        return True
    for axis in (0, 1):
        split = _guillotine_split(boxes, region, axis)
        if split is None:
            continue
        first, second, cut = split
        before = [b for b in boxes if b[axis] + b[axis + 2] <= cut]
        after = [b for b in boxes if b[axis] >= cut]
        return is_guillotine(before, first) and is_guillotine(after, second)
    return False


def _merged(free: Sequence[Rect]) -> list[Rect]:
    """Free rectangles plus the unions of neighbours that share a whole edge."""
    rects = list(free)
    changed = True
    while changed:
        changed = False
        for i, (ax, ay, aw, ah) in enumerate(rects):
            for j, (bx, by, bw, bh) in enumerate(rects):
                if i == j:
                    continue
                if ay == by and ah == bh and ax + aw == bx:
                    union = (ax, ay, aw + bw, ah)
                elif ax == bx and aw == bw and ay + ah == by:
                    union = (ax, ay, aw, ah + bh)
                else:
                    continue
                if union not in rects:
                    rects.append(union)
                    changed = True
    return rects


def _largest_free(sheet: _Sheet, kerf: int, width: int, height: int) -> tuple[int, int]:
    """The biggest leftover rectangle the saw can still cut out in one piece."""
    boxes = [(x, y, w, h) for x, y, w, h, _, _ in sheet.placed]
    for x, y, w, h in sorted(_merged(sheet.free), key=lambda r: (-r[2] * r[3], -r[2], -r[3], r[0], r[1])):
        if is_guillotine([*boxes, (x, y, w, h)], (0, 0, width, height)):
            return max(0, w - kerf), max(0, h - kerf)
    return 0, 0


def plan_sheets(
    sheet_width: int,
    sheet_height: int,
    panels: Sequence[Panel],
    kerf: int = 0,
    trim: int = 0,
    *,
    budget_s: float = 1.0,
    seed: int = 0,
) -> SheetPlan:
    """Build a 2D cutting plan with guillotine cuts.

    Args:
        sheet_width, sheet_height: size of the sheets to buy, in mm.
        panels: what has to be cut; ``rotate=False`` keeps a panel's orientation (grain).
        kerf: saw blade width in mm. trim: edge cut off on every side of a sheet, in mm.
        budget_s: time limit for the local search; it usually stops earlier on its own.
    """
    width, height = sheet_width - 2 * trim, sheet_height - 2 * trim
    if width <= 0 or height <= 0:
        raise ValueError("the trim leaves no usable area on the sheet")
    items: list[_Item] = []
    labels: list[str] = []
    for panel in panels:
        if panel.width <= 0 or panel.height <= 0 or panel.qty < 0:
            raise ValueError(f"invalid panel {panel.width}x{panel.height}x{panel.qty}")
        fits = panel.width <= width and panel.height <= height
        fits_rotated = panel.rotate and panel.height <= width and panel.width <= height
        if not (fits or fits_rotated):
            name = panel.label or f"{panel.width}x{panel.height}"
            raise ValueError(f"panel {name} does not fit in the usable area ({width}x{height} mm)")
        for _ in range(panel.qty):
            items.append(_Item(len(items), panel.width + kerf, panel.height + kerf, panel.rotate))
            labels.append(panel.label)
    capacity_w, capacity_h = width + kerf, height + kerf
    bound = lower_bound_sheets(sheet_width, sheet_height, panels, kerf, trim)
    sheets = _portfolio(items, capacity_w, capacity_h)
    if len(sheets) > bound:
        sheets = _improve(sheets, items, capacity_w, capacity_h, budget_s=budget_s, seed=seed)

    sheet_area = sheet_width * sheet_height
    groups: dict[tuple[tuple[int, int, int, int, bool, str], ...], SheetLayout] = {}
    for sheet in sheets:
        placements = sorted(
            (
                Placement(x + trim, y + trim, w - kerf, h - kerf, rotated, labels[index])
                for x, y, w, h, index, rotated in sheet.placed
            ),
            key=lambda p: (p.y, p.x),
        )
        key = tuple((p.x, p.y, p.width, p.height, p.rotated, p.label) for p in placements)
        if key in groups:
            groups[key].count += 1
            continue
        pieces = sum(p.width * p.height for p in placements)
        offcut = _largest_free(sheet, kerf, capacity_w, capacity_h)
        groups[key] = SheetLayout(placements, 1, pieces, sheet_area - pieces, offcut)
    layouts = sorted(groups.values(), key=lambda g: -g.count)
    pieces_area = sum(p.width * p.height * p.qty for p in panels)
    efficiency = 100 * pieces_area / (len(sheets) * sheet_area) if sheets else 100.0
    return SheetPlan(
        sheet_width,
        sheet_height,
        kerf,
        trim,
        layouts,
        len(sheets),
        bound,
        pieces_area,
        round(efficiency, 2),
    )
