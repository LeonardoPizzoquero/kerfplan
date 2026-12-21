"""Core 1D cutting-stock algorithms (pure Python, integer lengths in mm).

Kerf model: every piece consumes its length plus one saw kerf, and a bar of
length ``bar_length`` offers ``bar_length + kerf`` of capacity. So n pieces fit
when ``sum(lengths) + (n - 1) * kerf <= bar_length``.

Every solver takes ``(bar_length, kerf, order)`` where ``order`` is a sequence
of ``(piece_length, quantity)`` pairs, and returns a list of bars, each bar a
list of piece lengths.
"""

from __future__ import annotations

import bisect
import math
import random
import time
from collections import Counter
from collections.abc import Callable, Iterable, Sequence

Bar = list[int]
Bars = list[Bar]
Order = Sequence[tuple[int, int]]
Solver = Callable[[int, int, Order], Bars]


def _validate(bar_length: int, order: Order) -> None:
    for length, qty in order:
        if length <= 0 or qty < 0:
            raise ValueError(f"invalid piece ({length}, {qty})")
        if length > bar_length:
            raise ValueError(f"a piece of {length} mm does not fit in a bar of {bar_length} mm")


def used_length(bar: Sequence[int], kerf: int) -> int:
    """Material consumed by a bar's pieces, including the kerf between them."""
    return sum(bar) + max(0, len(bar) - 1) * kerf


def bar_fits(bar_length: int, kerf: int, bar: Sequence[int]) -> bool:
    return used_length(bar, kerf) <= bar_length


def _martello_toth_l2(capacity: int, sizes: Sequence[int]) -> int:
    """Martello-Toth L2 lower bound on bins, for item sizes that already include the kerf."""
    best = 0
    half = capacity / 2
    thresholds = sorted({0} | {s for s in sizes if s <= half})
    for k in thresholds:
        large = [s for s in sizes if s > capacity - k]
        medium = [s for s in sizes if capacity - k >= s > half]
        small = [s for s in sizes if half >= s >= k]
        spare = len(medium) * capacity - sum(medium)
        extra = max(0, math.ceil((sum(small) - spare) / capacity))
        best = max(best, len(large) + len(medium) + extra)
    return best


def lower_bound(bar_length: int, kerf: int, order: Order) -> int:
    """Proven minimum number of bars: max(material bound, Martello-Toth L2)."""
    capacity = bar_length + kerf
    sizes = [length + kerf for length, qty in order for _ in range(qty)]
    material = math.ceil(sum(sizes) / capacity) if sizes else 0
    return max(material, _martello_toth_l2(capacity, sizes))


def _expand(order: Order) -> list[int]:
    return sorted((length for length, qty in order for _ in range(qty)), reverse=True)


def ffd(bar_length: int, kerf: int, order: Order) -> Bars:
    """First Fit Decreasing: the textbook baseline most shop software uses."""
    _validate(bar_length, order)
    capacity = bar_length + kerf
    bars: Bars = []
    free: list[int] = []
    for piece in _expand(order):
        need = piece + kerf
        for i, room in enumerate(free):
            if room >= need:
                bars[i].append(piece)
                free[i] -= need
                break
        else:
            bars.append([piece])
            free.append(capacity - need)
    return bars


def bfd(bar_length: int, kerf: int, order: Order) -> Bars:
    """Best Fit Decreasing: put each piece in the bar it fills most tightly."""
    _validate(bar_length, order)
    capacity = bar_length + kerf
    bars: Bars = []
    by_room: list[tuple[int, int]] = []  # sorted (free room, bar index)
    for piece in _expand(order):
        need = piece + kerf
        pos = bisect.bisect_left(by_room, (need, -1))
        if pos < len(by_room):
            room, index = by_room.pop(pos)
            bars[index].append(piece)
            bisect.insort(by_room, (room - need, index))
        else:
            bars.append([piece])
            bisect.insort(by_room, (capacity - need, len(bars) - 1))
    return bars


def best_fill(capacity: int, kerf: int, demand: Counter[int]) -> Counter[int]:
    """Fill ONE bar of the given capacity as fully as possible (exact bounded knapsack).

    Bitset dynamic programming over reachable lengths, with binary splitting of
    quantities. Returns ``Counter({piece_length: count})``.
    """
    chunks: list[tuple[int, int, int]] = []  # (consumed length, piece length, multiplicity)
    for length, qty in sorted(demand.items(), reverse=True):
        need = length + kerf
        remaining = min(qty, capacity // need)
        size = 1
        while remaining > 0:
            take = min(size, remaining)
            chunks.append((need * take, length, take))
            remaining -= take
            size <<= 1
    mask = (1 << (capacity + 1)) - 1
    reachable = [1]  # reachable[i]: bitset of totals reachable with the first i chunks
    for consumed, _, _ in chunks:
        reachable.append((reachable[-1] | (reachable[-1] << consumed)) & mask)
    total = reachable[-1].bit_length() - 1
    chosen: Counter[int] = Counter()
    for i in range(len(chunks) - 1, -1, -1):
        if (reachable[i] >> total) & 1:
            continue
        consumed, length, take = chunks[i]
        chosen[length] += take
        total -= consumed
    return chosen


def _demand(order: Order) -> Counter[int]:
    demand: Counter[int] = Counter()
    for length, qty in order:
        demand[length] += qty
    return demand


def pattern_greedy(bar_length: int, kerf: int, order: Order) -> Bars:
    """Sequential heuristic: cut the fullest possible bar, then repeat that
    pattern as many times as the remaining demand allows."""
    _validate(bar_length, order)
    capacity = bar_length + kerf
    demand = _demand(order)
    bars: Bars = []
    while +demand:
        pattern = best_fill(capacity, kerf, +demand)
        repeats = min(demand[length] // count for length, count in pattern.items())
        bar = sorted(pattern.elements(), reverse=True)
        bars.extend(list(bar) for _ in range(repeats))
        for length, count in pattern.items():
            demand[length] -= count * repeats
    return bars


def _plan_key(bar_length: int, kerf: int, bars: Bars) -> tuple[int, int]:
    """Fewest bars first; among equals, prefer the largest single leftover (most reusable)."""
    leftovers = [bar_length - used_length(bar, kerf) for bar in bars]
    return len(bars), -max(leftovers, default=0)


def portfolio(bar_length: int, kerf: int, order: Order) -> Bars:
    """Run every constructive heuristic and keep the best plan."""
    plans = [
        pattern_greedy(bar_length, kerf, order),
        bfd(bar_length, kerf, order),
        ffd(bar_length, kerf, order),
    ]
    return min(plans, key=lambda bars: _plan_key(bar_length, kerf, bars))


def _sorted_bar(pattern: Counter[int]) -> Bar:
    return sorted(pattern.elements(), reverse=True)


def improve(bar_length: int, kerf: int, bars: Iterable[Bar], budget_s: float = 1.0, seed: int = 0) -> Bars:
    """Local search found with evolab.

    Re-pack the emptiest bar together with two others. If the three fit in two
    bars, one bar disappears; otherwise the slack is concentrated in one bar,
    which makes it easier to empty later.
    """
    rng = random.Random(seed)
    capacity = bar_length + kerf
    plan = [list(bar) for bar in bars]
    deadline = time.perf_counter() + budget_s
    stale = 0
    while len(plan) > 2 and time.perf_counter() < deadline and stale < 4000:
        plan.sort(key=lambda bar: used_length(bar, kerf))
        emptiest = 0 if rng.random() < 0.7 else rng.randrange(min(5, len(plan)))
        picked = [emptiest, *rng.sample([i for i in range(len(plan)) if i != emptiest], 2)]
        pool = Counter(piece for i in picked for piece in plan[i])
        first = best_fill(capacity, kerf, pool)
        rest = pool - first
        second = best_fill(capacity, kerf, rest) if +rest else Counter()
        rest -= second
        repacked = [_sorted_bar(first)]
        if +second:
            repacked.append(_sorted_bar(second))
        if +rest:
            last = _sorted_bar(rest)
            no_gain = used_length(last, kerf) >= used_length(plan[emptiest], kerf)
            if used_length(last, kerf) > bar_length or no_gain:
                stale += 1
                continue
            repacked.append(last)
        for i in sorted(picked, reverse=True):
            plan.pop(i)
        plan.extend(repacked)
        stale = 0 if len(repacked) < 3 else stale + 1
    return plan


def best_of(bar_length: int, kerf: int, order: Order, budget_s: float = 1.0) -> Bars:
    """Default solver: portfolio of constructive heuristics, then local search.
    Skips the search when the plan already meets the proven lower bound."""
    bars = portfolio(bar_length, kerf, order)
    if len(bars) > lower_bound(bar_length, kerf, order):
        bars = improve(bar_length, kerf, bars, budget_s)
    return bars


SOLVERS: dict[str, Solver] = {
    "ffd": ffd,
    "bfd": bfd,
    "pattern": pattern_greedy,
    "portfolio": portfolio,
    "best": best_of,
}
