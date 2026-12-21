"""2D sheet plans, checked by an independent validator: every panel exactly once, inside the
usable area, no overlap once the kerf is counted, rotation only where allowed, and every
layout cuttable with guillotine cuts."""

from __future__ import annotations

import random
from collections import Counter

import pytest

from kerfplan.sheets import Panel, SheetPlan, is_guillotine, lower_bound_sheets, plan_sheets

Box = tuple[int, int, int, int]  # x0, y0, x1, y1 (exclusive)


def guillotine(boxes: list[Box], region: Box) -> bool:
    """True if a straight cut across the whole region keeps splitting the boxes until one is left."""
    if len(boxes) <= 1:
        return True
    x0, y0, x1, y1 = region
    for cut in sorted({b[2] for b in boxes} | {b[0] for b in boxes}):
        if x0 < cut < x1 and all(b[2] <= cut or b[0] >= cut for b in boxes):
            left = [b for b in boxes if b[2] <= cut]
            right = [b for b in boxes if b[0] >= cut]
            if left and right:
                return guillotine(left, (x0, y0, cut, y1)) and guillotine(right, (cut, y0, x1, y1))
    for cut in sorted({b[3] for b in boxes} | {b[1] for b in boxes}):
        if y0 < cut < y1 and all(b[3] <= cut or b[1] >= cut for b in boxes):
            top = [b for b in boxes if b[3] <= cut]
            bottom = [b for b in boxes if b[1] >= cut]
            if top and bottom:
                return guillotine(top, (x0, y0, x1, cut)) and guillotine(bottom, (x0, cut, x1, y1))
    return False


def check(plan: SheetPlan, panels: list[Panel]) -> None:
    kerf, trim = plan.kerf, plan.trim
    right, bottom = plan.sheet_width - trim + kerf, plan.sheet_height - trim + kerf
    cut: Counter[tuple[int, int, str]] = Counter()
    for layout in plan.layouts:
        boxes = []
        for p in layout.placements:
            assert p.x >= trim
            assert p.y >= trim
            box = (p.x, p.y, p.x + p.width + kerf, p.y + p.height + kerf)
            assert box[2] <= right, "panel outside the usable area"
            assert box[3] <= bottom, "panel outside the usable area"
            boxes.append(box)
            w, h = (p.height, p.width) if p.rotated else (p.width, p.height)
            cut[(w, h, p.label)] += layout.count
        for i, a in enumerate(boxes):
            for b in boxes[i + 1 :]:
                assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], "panels overlap"
        assert guillotine(boxes, (trim, trim, right, bottom)), "layout needs a non-guillotine cut"
        assert layout.pieces_area == sum(p.width * p.height for p in layout.placements)
    wanted: Counter[tuple[int, int, str]] = Counter()
    for panel in panels:
        wanted[(panel.width, panel.height, panel.label)] += panel.qty
    assert cut == wanted, "the plan does not cut exactly the order"
    for layout in plan.layouts:
        for p in layout.placements:
            panel = next(q for q in panels if q.label == p.label)
            assert panel.rotate or not p.rotated, "a grain-locked panel was rotated"
    assert sum(layout.count for layout in plan.layouts) == plan.sheets_used
    assert plan.sheets_used >= plan.lower_bound


def random_order(rng: random.Random) -> list[Panel]:
    return [
        Panel(
            rng.randint(80, 1300),
            rng.randint(80, 900),
            rng.randint(1, 8),
            label=f"p{i}",
            rotate=rng.random() < 0.8,
        )
        for i in range(rng.randint(1, 9))
    ]


@pytest.mark.parametrize("seed", range(25))
def test_random_orders_give_valid_guillotine_plans(seed: int) -> None:
    rng = random.Random(seed)
    panels = random_order(rng)
    kerf, trim = rng.choice([0, 3, 4]), rng.choice([0, 10])
    plan = plan_sheets(2750, 1850, panels, kerf=kerf, trim=trim, budget_s=0.3)
    check(plan, panels)


def test_four_quarters_fill_one_sheet() -> None:
    panels = [Panel(1000, 500, 4, "q")]
    plan = plan_sheets(2000, 1000, panels)
    check(plan, panels)
    assert plan.sheets_used == plan.lower_bound == 1
    assert plan.efficiency_pct == 100.0
    assert plan.layouts[0].waste_area == 0


def test_kerf_and_trim_take_their_room() -> None:
    # Without kerf, two 1000 mm panels fill a 2000 mm sheet; with a 4 mm kerf they cannot.
    assert plan_sheets(2000, 600, [Panel(1000, 600, 2)]).sheets_used == 1
    assert plan_sheets(2000, 600, [Panel(1000, 600, 2)], kerf=4).sheets_used == 2
    plan = plan_sheets(2020, 620, [Panel(1000, 600, 2, "a")], kerf=0, trim=10)
    check(plan, [Panel(1000, 600, 2, "a")])
    assert plan.sheets_used == 1
    assert {(p.x, p.y) for p in plan.layouts[0].placements} == {(10, 10), (1010, 10)}


def test_grain_locked_panels_keep_their_orientation() -> None:
    # Rotated, these would fit three per sheet; locked, only two.
    free = plan_sheets(1200, 1000, [Panel(1000, 400, 3, "f")])
    locked = plan_sheets(1200, 1000, [Panel(1000, 400, 3, "l", rotate=False)])
    assert free.sheets_used == 1
    assert locked.sheets_used == 2
    check(locked, [Panel(1000, 400, 3, "l", rotate=False)])


def test_identical_sheets_are_grouped_and_offcuts_reported() -> None:
    panels = [Panel(1000, 1000, 6, "x")]
    plan = plan_sheets(2000, 1200, panels)
    check(plan, panels)
    assert plan.sheets_used == 3
    assert [layout.count for layout in plan.layouts] == [3]
    assert plan.layouts[0].largest_offcut == (2000, 200)


def test_lower_bound_counts_panels_that_cannot_share_a_sheet() -> None:
    # Each panel is more than half the sheet both ways: four of them need four sheets,
    # even though their area alone would fit in three.
    panels = [Panel(1100, 600, 4)]
    assert lower_bound_sheets(2000, 1000, panels) == 4
    assert plan_sheets(2000, 1000, panels).sheets_used == 4


def test_the_plan_is_deterministic() -> None:
    panels = random_order(random.Random(99))
    first = plan_sheets(2750, 1850, panels, kerf=4, budget_s=5)
    again = plan_sheets(2750, 1850, panels, kerf=4, budget_s=5)
    assert first == again


def test_local_search_never_adds_sheets() -> None:
    rng = random.Random(7)
    for _ in range(5):
        panels = random_order(rng)
        quick = plan_sheets(2750, 1850, panels, kerf=4, budget_s=0)
        searched = plan_sheets(2750, 1850, panels, kerf=4, budget_s=1)
        assert searched.sheets_used <= quick.sheets_used


def test_invalid_input_is_rejected() -> None:
    with pytest.raises(ValueError, match="does not fit"):
        plan_sheets(1000, 500, [Panel(1200, 100, 1, "long")])
    with pytest.raises(ValueError, match="does not fit"):
        plan_sheets(1000, 500, [Panel(400, 800, 1, rotate=False)])
    with pytest.raises(ValueError, match="no usable area"):
        plan_sheets(100, 100, [Panel(10, 10, 1)], trim=50)
    with pytest.raises(ValueError, match="invalid panel"):
        plan_sheets(1000, 500, [Panel(0, 10, 1)])


def test_empty_order() -> None:
    plan = plan_sheets(1000, 500, [])
    assert plan.sheets_used == plan.lower_bound == 0
    assert plan.layouts == []


def test_guillotine_check_rejects_a_pinwheel() -> None:
    # Five rectangles in a pinwheel: no straight cut crosses the square without hitting one.
    pinwheel = [(0, 0, 2, 1), (2, 0, 1, 2), (1, 2, 2, 1), (0, 1, 1, 2), (1, 1, 1, 1)]
    assert not is_guillotine(pinwheel, (0, 0, 3, 3))
    boxes = [(x, y, x + w, y + h) for x, y, w, h in pinwheel]
    assert not guillotine(boxes, (0, 0, 3, 3))
    assert is_guillotine([(0, 0, 1, 3), (1, 0, 2, 3)], (0, 0, 3, 3))
