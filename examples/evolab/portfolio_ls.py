"""Portfolio + local search: start from the best of (DP pattern greedy, BFD, FFD), then
repeatedly re-pack the emptiest bar with two others. If the three fit in two bars, a bar
disappears; otherwise slack is concentrated in one bar so it is easier to empty later."""

from __future__ import annotations

import bisect
import random
import time
import math
from collections import Counter

Bars = list[list[int]]


def _check(L: int, kerf: int, items: list[tuple[int, int]]) -> None:
    for w, q in items:
        if w <= 0 or q < 0:
            raise ValueError(f"invalid item ({w}, {q})")
        if w > L:
            raise ValueError(f"piece of {w} does not fit in a bar of {L}")


def lower_bound(L: int, kerf: int, items: list[tuple[int, int]]) -> int:
    """max(material bound, pieces that need a bar of their own)."""
    cap = L + kerf
    total = sum((w + kerf) * q for w, q in items)
    l1 = math.ceil(total / cap) if total else 0
    big = sum(q for w, q in items if 2 * (w + kerf) > cap)
    return max(l1, big)


def bar_fits(L: int, kerf: int, bar: list[int]) -> bool:
    return sum(bar) + max(0, len(bar) - 1) * kerf <= L


def _expand(items: list[tuple[int, int]]) -> list[int]:
    return sorted((w for w, q in items for _ in range(q)), reverse=True)


def ffd(L: int, kerf: int, items: list[tuple[int, int]]) -> Bars:
    """First Fit Decreasing: the textbook baseline."""
    _check(L, kerf, items)
    cap = L + kerf
    bars: Bars = []
    free: list[int] = []
    for w in _expand(items):
        need = w + kerf
        for i, f in enumerate(free):
            if f >= need:
                bars[i].append(w)
                free[i] -= need
                break
        else:
            bars.append([w])
            free.append(cap - need)
    return bars


def bfd(L: int, kerf: int, items: list[tuple[int, int]]) -> Bars:
    """Best Fit Decreasing: put each piece in the bar it fills most tightly."""
    _check(L, kerf, items)
    cap = L + kerf
    bars: Bars = []
    keys: list[tuple[int, int]] = []  # sorted (free, bar index)
    for w in _expand(items):
        need = w + kerf
        j = bisect.bisect_left(keys, (need, -1))
        if j < len(keys):
            f, i = keys.pop(j)
            bars[i].append(w)
            bisect.insort(keys, (f - need, i))
        else:
            bars.append([w])
            bisect.insort(keys, (cap - need, len(bars) - 1))
    return bars


def best_fill(capacity: int, kerf: int, demand: dict[int, int]) -> Counter:
    """Fill ONE bar as fully as possible (bounded knapsack, exact).

    Bitset dynamic programming over reachable lengths with binary splitting of
    quantities; returns Counter{length: count}.
    """
    parts: list[tuple[int, int, int]] = []  # (consumed, length, multiplicity)
    for w, q in sorted(demand.items(), reverse=True):
        need = w + kerf
        q = min(q, capacity // need)
        k = 1
        while q > 0:
            m = min(k, q)
            parts.append((need * m, w, m))
            q -= m
            k <<= 1
    mask = (1 << (capacity + 1)) - 1
    reach = [1]
    for size, _, _ in parts:
        reach.append((reach[-1] | (reach[-1] << size)) & mask)
    s = reach[-1].bit_length() - 1
    chosen: Counter = Counter()
    for i in range(len(parts) - 1, -1, -1):
        if (reach[i] >> s) & 1:
            continue
        size, w, m = parts[i]
        chosen[w] += m
        s -= size
    return chosen


def pattern_greedy(L: int, kerf: int, items: list[tuple[int, int]]) -> Bars:
    """Sequential heuristic: repeatedly cut the fullest possible bar and reuse
    that pattern as many times as the remaining demand allows."""
    _check(L, kerf, items)
    cap = L + kerf
    demand = Counter()
    for w, q in items:
        demand[w] += q
    bars: Bars = []
    while +demand:
        pat = best_fill(cap, kerf, +demand)
        reps = min(demand[w] // c for w, c in pat.items())
        bar = sorted(pat.elements(), reverse=True)
        bars.extend([list(bar) for _ in range(reps)])
        for w, c in pat.items():
            demand[w] -= c * reps
    return bars


def best_of(L: int, kerf: int, items: list[tuple[int, int]]) -> Bars:
    """Portfolio: run every heuristic, keep the plan with fewest bars
    (ties broken by the larger usable leftover in the emptiest bar)."""
    plans = [pattern_greedy(L, kerf, items), bfd(L, kerf, items), ffd(L, kerf, items)]

    def key(bars: Bars):
        leftovers = [L - sum(b) - (len(b) - 1) * kerf for b in bars]
        return (len(bars), -max(leftovers, default=0))

    return min(plans, key=key)


SOLVERS = {"ffd": ffd, "bfd": bfd, "pattern": pattern_greedy, "best": best_of}



def _used(bar, kerf):
    return sum(bar) + (len(bar) - 1) * kerf


def improve(L, kerf, bars, budget=1.5, seed=0):
    rng = random.Random(seed)
    cap = L + kerf
    bars = [list(b) for b in bars]
    t_end = time.perf_counter() + budget
    stale = 0
    while len(bars) > 2 and time.perf_counter() < t_end and stale < 4000:
        bars.sort(key=lambda b: _used(b, kerf))
        e = 0 if rng.random() < 0.7 else rng.randrange(min(5, len(bars)))
        others = rng.sample([i for i in range(len(bars)) if i != e], 2)
        idx = [e] + others
        pool = Counter(w for i in idx for w in bars[i])
        b1 = best_fill(cap, kerf, pool)
        rest = pool - b1
        b2 = best_fill(cap, kerf, rest) if +rest else Counter()
        rest2 = rest - b2
        new = [sorted(b1.elements(), reverse=True)]
        if +b2:
            new.append(sorted(b2.elements(), reverse=True))
        if +rest2:
            last = sorted(rest2.elements(), reverse=True)
            if _used(last, kerf) > L:
                stale += 1
                continue
            if _used(last, kerf) >= _used(bars[e], kerf) and len(new) + 1 == 3:
                stale += 1
                continue
            new.append(last)
        for i in sorted(idx, reverse=True):
            bars.pop(i)
        bars.extend(new)
        stale = 0 if len(new) < 3 else stale + 1
    return bars


def solve(L, kerf, items):
    items = [tuple(x) for x in items]
    bars = best_of(L, kerf, items)
    return improve(L, kerf, bars)
