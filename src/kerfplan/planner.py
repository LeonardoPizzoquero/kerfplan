"""Shop-floor cutting plans: several bar sizes, offcuts in stock, saw kerf and
reusable leftovers. This is the part academic benchmarks usually skip.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Any

from kerfplan.algorithms import Bar, best_fill, best_of, lower_bound, used_length


@dataclass
class Stock:
    """A bar size available for cutting. ``qty=None`` means unlimited (bars to buy)."""

    length: int
    qty: int | None = None
    label: str = ""

    @property
    def name(self) -> str:
        return self.label or str(self.length)


@dataclass
class Piece:
    """A piece the order needs: ``qty`` pieces of ``length`` mm."""

    length: int
    qty: int
    label: str = ""


@dataclass
class PatternUse:
    """One cutting pattern and how many bars are cut that way."""

    stock_length: int
    stock_label: str
    pieces: list[int]
    count: int
    leftover: int
    reusable: bool  # leftover >= min_leftover: goes back to the rack instead of scrap


@dataclass
class Plan:
    patterns: list[PatternUse]
    bars_used: dict[str, int]
    material_mm: int
    pieces_mm: int
    scrap_mm: int
    reusable_mm: int
    kerf_mm: int
    efficiency_pct: float
    lower_bound: int | None = None
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _greedy_multi_stock(stocks: list[Stock], kerf: int, demand: Counter[int]) -> list[tuple[Stock, Bar, int]]:
    """Pattern greedy across stock sizes. Each step picks the (stock, pattern)
    pair with the best utilization; limited stock such as offcuts wins ties."""
    available = {id(s): s.qty for s in stocks}
    uses: list[tuple[Stock, Bar, int]] = []
    while +demand:
        best: tuple[tuple[float, bool, int], Stock, Counter[int]] | None = None
        for stock in stocks:
            if available[id(stock)] == 0:
                continue
            pattern = best_fill(stock.length + kerf, kerf, +demand)
            if not pattern:
                continue
            utilization = used_length(list(pattern.elements()), kerf) / stock.length
            key = (round(utilization, 6), stock.qty is not None, -stock.length)
            if best is None or key > best[0]:
                best = (key, stock, pattern)
        if best is None:
            raise ValueError("the order cannot be cut from the stock given (limited stock ran out)")
        _, stock, pattern = best
        repeats = min(demand[length] // count for length, count in pattern.items())
        remaining = available[id(stock)]
        if remaining is not None:
            repeats = min(repeats, remaining)
            available[id(stock)] = remaining - repeats
        uses.append((stock, sorted(pattern.elements(), reverse=True), repeats))
        for length, count in pattern.items():
            demand[length] -= count * repeats
    return uses


def plan_cuts(stocks: list[Stock], pieces: list[Piece], kerf: int = 0, min_leftover: int = 0) -> Plan:
    """Build a cutting plan.

    Args:
        stocks: bar sizes available. ``qty=None`` for unlimited new bars; a number
            for limited stock such as offcuts on the rack, used first when equally good.
        pieces: what has to be cut.
        kerf: saw blade width in mm.
        min_leftover: leftovers at least this long are reusable, not scrap.
    """
    if not stocks:
        raise ValueError("at least one stock size is required")
    longest = max(s.length for s in stocks)
    for piece in pieces:
        if piece.length > longest:
            name = piece.label or piece.length
            raise ValueError(f"piece {name} ({piece.length} mm) is longer than every bar ({longest} mm)")
    demand: Counter[int] = Counter()
    for piece in pieces:
        demand[piece.length] += piece.qty
    order = sorted(demand.items(), reverse=True)

    bound: int | None = None
    uses: list[tuple[Stock, Bar, int]]
    if len(stocks) == 1 and stocks[0].qty is None:
        stock = stocks[0]
        grouped = Counter(tuple(sorted(bar, reverse=True)) for bar in best_of(stock.length, kerf, order))
        uses = [(stock, list(bar), count) for bar, count in grouped.most_common()]
        bound = lower_bound(stock.length, kerf, order)
    else:
        ordered = sorted(stocks, key=lambda s: (s.qty is None, s.length))
        uses = _greedy_multi_stock(ordered, kerf, demand)

    patterns: list[PatternUse] = []
    bars_used: Counter[str] = Counter()
    material = pieces_mm = scrap = reusable = kerf_total = 0
    for stock, bar, count in uses:
        used = used_length(bar, kerf)
        leftover = stock.length - used
        keep = min_leftover > 0 and leftover >= min_leftover
        patterns.append(PatternUse(stock.length, stock.name, bar, count, leftover, keep))
        bars_used[stock.name] += count
        material += stock.length * count
        pieces_mm += sum(bar) * count
        kerf_total += (used - sum(bar)) * count
        if keep:
            reusable += leftover * count
        else:
            scrap += leftover * count
    efficiency = 100 * pieces_mm / material if material else 100.0
    return Plan(
        patterns,
        dict(bars_used),
        material,
        pieces_mm,
        scrap,
        reusable,
        kerf_total,
        round(efficiency, 2),
        bound,
    )
