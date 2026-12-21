import itertools
import random
from collections import Counter

import pytest

from kerfplan import SOLVERS, best_fill, improve, lower_bound
from kerfplan.algorithms import Order, bar_fits


def random_order(rng: random.Random, n_types: int = 8) -> list[tuple[int, int]]:
    return [(rng.randint(150, 3200), rng.randint(1, 12)) for _ in range(n_types)]


def ordered_pieces(order: Order) -> Counter[int]:
    demand: Counter[int] = Counter()
    for length, qty in order:
        demand[length] += qty
    return demand


def test_best_fill_matches_brute_force() -> None:
    rng = random.Random(1)
    for _ in range(30):
        capacity, kerf = rng.randint(800, 3000), rng.choice([0, 3])
        demand = Counter({rng.randint(100, 900): rng.randint(1, 3) for _ in range(4)})
        chosen = best_fill(capacity, kerf, demand)
        used = sum((length + kerf) * count for length, count in chosen.items())
        lengths = list(demand)
        best = max(
            total
            for counts in itertools.product(*[range(demand[length] + 1) for length in lengths])
            if (total := sum((length + kerf) * c for length, c in zip(lengths, counts, strict=True)))
            <= capacity
        )
        assert used == best


@pytest.mark.parametrize("solver", list(SOLVERS))
def test_solvers_cut_exactly_the_order(solver: str) -> None:
    rng = random.Random(7)
    for _ in range(5):
        order = random_order(rng)
        kerf = rng.choice([0, 3])
        bars = SOLVERS[solver](6000, kerf, order)
        assert all(bar_fits(6000, kerf, bar) for bar in bars)
        assert Counter(piece for bar in bars for piece in bar) == ordered_pieces(order)
        assert len(bars) >= lower_bound(6000, kerf, order)


def test_best_is_never_worse_than_ffd() -> None:
    rng = random.Random(3)
    for _ in range(5):
        order = random_order(rng, 15)
        assert len(SOLVERS["best"](6000, 3, order)) <= len(SOLVERS["ffd"](6000, 3, order))


def test_improve_keeps_pieces_and_never_adds_bars() -> None:
    rng = random.Random(11)
    order = random_order(rng, 12)
    start = SOLVERS["ffd"](6000, 2, order)
    improved = improve(6000, 2, start, budget_s=0.3)
    assert len(improved) <= len(start)
    assert Counter(p for bar in improved for p in bar) == ordered_pieces(order)


def test_lower_bound_counts_pieces_needing_their_own_bar() -> None:
    assert lower_bound(6000, 0, [(3500, 4)]) == 4
    assert lower_bound(6000, 0, []) == 0


@pytest.mark.parametrize("order", [[(7000, 1)], [(0, 1)], [(100, -1)]])
def test_invalid_orders_are_rejected(order: list[tuple[int, int]]) -> None:
    with pytest.raises(ValueError, match="piece"):
        SOLVERS["ffd"](6000, 0, order)
