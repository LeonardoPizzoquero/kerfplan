"""Shop-floor cutting plans: several bar sizes, offcuts in stock, saw kerf,
reusable leftovers. This is the part academic benchmarks usually skip.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass, field

from cortes.algorithms import bar_fits, best_fill, best_of, lower_bound


@dataclass
class Stock:
    length: int
    qty: int | None = None  # None = unlimited (buy as many as needed)
    label: str = ""


@dataclass
class Piece:
    length: int
    qty: int
    label: str = ""


@dataclass
class PatternUse:
    stock_length: int
    stock_label: str
    pieces: list[int]
    count: int
    leftover: int
    reusable: bool  # leftover >= min_leftover: goes back to the rack, not to scrap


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

    def to_dict(self) -> dict:
        return asdict(self)


def _stock_name(s: Stock) -> str:
    return s.label or f"{s.length}"


def _greedy_multi(stocks: list[Stock], kerf: int, demand: Counter) -> list[tuple[Stock, list[int], int]]:
    """Pattern greedy across stock types: each step picks the (stock, pattern)
    with the best utilization; limited stocks (offcuts) win ties."""
    avail = {id(s): s.qty for s in stocks}
    out = []
    while +demand:
        best = None
        for s in stocks:
            if avail[id(s)] == 0:
                continue
            pat = best_fill(s.length + kerf, kerf, +demand)
            if not pat:
                continue
            used = sum(w * c for w, c in pat.items()) + (sum(pat.values()) - 1) * kerf
            util = used / s.length
            key = (round(util, 6), s.qty is not None, -s.length)
            if best is None or key > best[0]:
                best = (key, s, pat)
        if best is None:
            raise ValueError("demand cannot be met with the stock given (pieces longer than every bar, or limited stock ran out)")
        _, s, pat = best
        reps = min(demand[w] // c for w, c in pat.items())
        if avail[id(s)] is not None:
            reps = min(reps, avail[id(s)])
            avail[id(s)] -= reps
        out.append((s, sorted(pat.elements(), reverse=True), reps))
        for w, c in pat.items():
            demand[w] -= c * reps
    return out


def plan_cuts(stocks: list[Stock], pieces: list[Piece], kerf: int = 0, min_leftover: int = 0) -> Plan:
    """Build a cutting plan.

    stocks: bar sizes available (qty=None for unlimited, e.g. new 6 m bars;
            a number for offcuts already on the rack, which are used first when equally good).
    pieces: what has to be cut.
    kerf: saw blade width in mm.
    min_leftover: leftovers at least this long count as reusable, not scrap.
    """
    if not stocks:
        raise ValueError("at least one stock size is required")
    longest = max(s.length for s in stocks)
    for p in pieces:
        if p.length > longest:
            raise ValueError(f"piece {p.label or p.length} ({p.length} mm) is longer than every bar ({longest} mm)")
    demand: Counter = Counter()
    for p in pieces:
        demand[p.length] += p.qty
    items = sorted(demand.items(), reverse=True)

    uses: list[tuple[Stock, list[int], int]]
    lb = None
    if len(stocks) == 1 and stocks[0].qty is None:
        s = stocks[0]
        bars = best_of(s.length, kerf, items)
        grouped = Counter(tuple(sorted(b, reverse=True)) for b in bars)
        uses = [(s, list(k), c) for k, c in grouped.most_common()]
        lb = lower_bound(s.length, kerf, items)
    else:
        uses = _greedy_multi(sorted(stocks, key=lambda s: (s.qty is None, s.length)), kerf, Counter(demand))

    patterns, bars_used = [], Counter()
    material = pieces_mm = scrap = reusable = kerf_total = 0
    for s, bar, count in uses:
        assert bar_fits(s.length, kerf, bar)
        cuts_kerf = (len(bar) - 1) * kerf
        left = s.length - sum(bar) - cuts_kerf
        ok = min_leftover > 0 and left >= min_leftover
        patterns.append(PatternUse(s.length, _stock_name(s), bar, count, left, ok))
        bars_used[_stock_name(s)] += count
        material += s.length * count
        pieces_mm += sum(bar) * count
        kerf_total += cuts_kerf * count
        if ok:
            reusable += left * count
        else:
            scrap += left * count
    eff = 100 * pieces_mm / material if material else 100.0
    return Plan(patterns, dict(bars_used), material, pieces_mm, scrap, reusable, kerf_total,
                round(eff, 2), lb)
