"""Reproducible benchmark: every solver on every instance family (dev + holdout).

python benchmarks/run.py            # prints a markdown table
"""

from __future__ import annotations

import importlib.util
import sys
import time
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kerfplan.algorithms import SOLVERS, bar_fits, lower_bound

SOLVER_NAMES = ["ffd", "bfd", "pattern", "portfolio", "best"]
GENERATOR = ROOT / "evolab" / "cutting-stock-1d" / "prepare.py"


def load_generator() -> ModuleType:
    spec = importlib.util.spec_from_file_location("generator", GENERATOR)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def instances(gen: ModuleType) -> list[tuple[str, Callable[[int], dict[str, Any]], int]]:
    return (
        [("shop", gen.shop, s) for s in (1, 2, 3, 4, 101, 102)]
        + [("uniform", gen.uniform, s) for s in (5, 6, 7, 103, 104)]
        + [("large", gen.large, s) for s in (8, 9, 10, 105, 106)]
        + [("triplets", gen.triplets, s) for s in (107, 108, 109)]
    )


def main() -> None:
    cases = instances(load_generator())
    excess: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    seconds: dict[str, float] = defaultdict(float)
    bounds: dict[str, int] = defaultdict(int)
    for family, generate, seed in cases:
        instance = generate(seed)
        bar_length, kerf = instance["bar_length"], instance["kerf"]
        pieces = [(length, qty) for length, qty in instance["items"]]
        bound = max(lower_bound(bar_length, kerf, pieces), instance.get("optimum", 0))
        bounds[family] += bound
        for name in SOLVER_NAMES:
            start = time.perf_counter()
            bars = SOLVERS[name](bar_length, kerf, pieces)
            seconds[name] += time.perf_counter() - start
            assert all(bar_fits(bar_length, kerf, bar) for bar in bars)
            excess[name][family] += len(bars) - bound

    families = list(dict.fromkeys(family for family, _, _ in cases))
    print("Bars above the proven lower bound (lower is better; 0 = optimal)\n")
    print("| solver | " + " | ".join(f"{f} (bound {bounds[f]})" for f in families) + " | total | time |")
    print("|---" * (len(families) + 3) + "|")
    for name in SOLVER_NAMES:
        cells = " | ".join(str(excess[name][f]) for f in families)
        total = sum(excess[name].values())
        print(f"| `{name}` | {cells} | **{total}** | {seconds[name]:.1f}s |")


if __name__ == "__main__":
    main()
