import pytest

from kerfplan import Piece, Stock, plan_cuts


def test_single_stock_plan_reports_lower_bound() -> None:
    plan = plan_cuts([Stock(6000)], [Piece(2000, 6)])
    assert plan.bars_used == {"6000": 2}
    assert plan.lower_bound == 2
    assert plan.efficiency_pct == 100.0


def test_offcuts_are_used_and_leftovers_classified() -> None:
    plan = plan_cuts(
        [Stock(6000), Stock(2400, qty=2, label="offcut")],
        [Piece(2300, 2), Piece(1000, 5)],
        kerf=3,
        min_leftover=500,
    )
    assert plan.bars_used.get("offcut") == 2
    assert all(p.reusable == (p.leftover >= 500) for p in plan.patterns)
    assert plan.pieces_mm == 2300 * 2 + 1000 * 5
    assert plan.material_mm == plan.pieces_mm + plan.scrap_mm + plan.reusable_mm + plan.kerf_mm


def test_limited_stock_that_runs_out_is_an_error() -> None:
    with pytest.raises(ValueError, match="cannot be cut"):
        plan_cuts([Stock(3000, qty=1)], [Piece(2000, 3)])


@pytest.mark.parametrize(
    ("stocks", "pieces", "message"),
    [
        ([], [Piece(100, 1)], "at least one stock"),
        ([Stock(3000)], [Piece(3500, 1)], "longer than every bar"),
    ],
)
def test_invalid_input(stocks: list[Stock], pieces: list[Piece], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        plan_cuts(stocks, pieces)
