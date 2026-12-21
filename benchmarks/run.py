"""Reproducible benchmark: every solver on every instance (dev + holdout families).

    python benchmarks/run.py            # prints a markdown table
"""

from __future__ import annotations

import importlib.util
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cortes.algorithms import SOLVERS, bar_fits, lower_bound  # noqa: E402

spec = importlib.util.spec_from_file_location("gen", ROOT / "evolab" / "cutting-stock-1d" / "prepare.py")
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)

INSTANCES = (
    [("shop", gen.shop, s) for s in (1, 2, 3, 4, 101, 102)]
    + [("uniform", gen.uniform, s) for s in (5, 6, 7, 103, 104)]
    + [("large", gen.large, s) for s in (8, 9, 10, 105, 106)]
    + [("triplets", gen.triplets, s) for s in (107, 108, 109)]
)


def main() -> None:
    order = ["ffd", "bfd", "pattern", "portfolio", "best"]
    excess = defaultdict(lambda: defaultdict(int))
    secs = defaultdict(float)
    bounds = defaultdict(int)
    for fam, fn, seed in INSTANCES:
        inst = fn(seed)
        L, kerf, items = inst["L"], inst["kerf"], [tuple(x) for x in inst["items"]]
        lb = max(lower_bound(L, kerf, items), inst.get("optimum", 0))
        bounds[fam] += lb
        for name in order:
            t0 = time.perf_counter()
            bars = SOLVERS[name](L, kerf, items)
            secs[name] += time.perf_counter() - t0
            assert all(bar_fits(L, kerf, b) for b in bars)
            excess[name][fam] += len(bars) - lb
    fams = list(dict.fromkeys(f for f, _, _ in INSTANCES))
    print("Bars above the proven lower bound (lower is better; 0 = optimal)\n")
    print("| solver | " + " | ".join(f"{f} (bound {bounds[f]})" for f in fams) + " | total | time |")
    print("|---" * (len(fams) + 3) + "|")
    for name in order:
        row = [str(excess[name][f]) for f in fams]
        print(f"| `{name}` | " + " | ".join(row) + f" | **{sum(excess[name].values())}** | {secs[name]:.1f}s |")


if __name__ == "__main__":
    main()
