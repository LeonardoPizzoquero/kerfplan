"""Write the reference cases that the TypeScript port must reproduce exactly.

Run from the repository root after any change to the Python solvers:

    python web/scripts/parity_fixtures.py

CI regenerates the file and fails if it differs from the committed one, so a
change to the Python library cannot silently drift away from the web app.
"""

from __future__ import annotations

import json
import random
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from kerfplan import algorithms  # noqa: E402
from kerfplan.planner import Piece, Stock, plan_cuts  # noqa: E402

OUTPUT = ROOT / "web" / "src" / "solver" / "__fixtures__" / "parity.json"
# Long enough that the local search always stops on its own stale limit, never on the clock:
# that is the only regime in which two implementations can agree move by move.
SEARCH_BUDGET_S = 600.0
PLAN_CUTS_MAX_S = 0.3  # plan_cuts uses the default 1 s budget; keep cases far below it


def rng_cases() -> list[dict[str, object]]:
    cases: list[dict[str, object]] = []
    for seed in (0, 1, 12345, 2**40 + 7):
        rng = random.Random(seed)
        uint32 = [rng.getrandbits(32) for _ in range(8)]
        floats = [rng.random() for _ in range(8)]
        ranges = [[n, rng.randrange(n)] for n in (1, 2, 3, 5, 7, 100, 1000, 2**20 + 1, 2**31 + 3)]
        samples = [[n, rng.sample(range(n), 2)] for n in (3, 5, 21, 22, 40)]
        cases.append({"seed": seed, "uint32": uint32, "floats": floats, "ranges": ranges, "samples": samples})
    return cases


def instances() -> list[dict[str, object]]:
    rng = random.Random(2026)
    found: list[dict[str, object]] = [
        {"bar": 6000, "kerf": 3, "order": [[2300, 6], [1200, 10], [850, 25], [430, 40]]},
        {"bar": 6000, "kerf": 0, "order": [[3000, 4]]},
        {"bar": 1000, "kerf": 5, "order": [[1000, 2], [10, 3]]},
    ]
    for _ in range(30):
        bar = rng.choice([2400, 3000, 6000, 6100])
        kerf = rng.choice([0, 2, 3, 5])
        lengths = rng.sample(range(150, bar // 2), rng.randint(2, 6))
        order = sorted(([length, rng.randint(1, 12)] for length in lengths), reverse=True)
        found.append({"bar": bar, "kerf": kerf, "order": order})
    # Larger shop-like orders, where the local search usually removes bars.
    for _ in range(12):
        lengths = rng.sample(range(300, 2900), rng.randint(8, 14))
        order = sorted(([length, rng.randint(2, 25)] for length in lengths), reverse=True)
        found.append({"bar": 6000, "kerf": rng.choice([2, 3, 4]), "order": order})
    return found


def solver_cases() -> list[dict[str, object]]:
    cases = []
    for inst in instances():
        bar, kerf = int(inst["bar"]), int(inst["kerf"])  # type: ignore[call-overload]
        order = [tuple(pair) for pair in inst["order"]]  # type: ignore[attr-defined]
        start = algorithms.portfolio(bar, kerf, order)
        started = time.perf_counter()
        improved = algorithms.improve(bar, kerf, start, budget_s=SEARCH_BUDGET_S, seed=0)
        if time.perf_counter() - started > SEARCH_BUDGET_S / 2:
            raise RuntimeError("local search came close to the clock; the case is not reproducible")
        cases.append(
            {
                **inst,
                "lower_bound": algorithms.lower_bound(bar, kerf, order),
                "ffd": algorithms.ffd(bar, kerf, order),
                "bfd": algorithms.bfd(bar, kerf, order),
                "pattern": algorithms.pattern_greedy(bar, kerf, order),
                "portfolio": start,
                "improve": improved,
            }
        )
    return cases


def best_fill_cases() -> list[dict[str, object]]:
    rng = random.Random(7)
    cases = []
    for _ in range(40):
        capacity = rng.choice([1003, 2405, 6003, 6105, 12003])
        kerf = rng.choice([0, 3, 5])
        kinds = rng.randint(1, 7)
        demand = Counter({rng.randrange(50, capacity // 2): rng.randint(1, 9) for _ in range(kinds)})
        chosen = algorithms.best_fill(capacity, kerf, demand)
        cases.append(
            {
                "capacity": capacity,
                "kerf": kerf,
                "demand": sorted(demand.items()),
                "chosen": sorted(chosen.items()),
            }
        )
    return cases


def plan_cases() -> list[dict[str, object]]:
    scenarios: list[dict[str, object]] = [
        {
            "stocks": [[6000, None, ""], [2400, 3, "offcut"]],
            "pieces": [[1200, 10, "post"], [850, 25, ""], [430, 40, ""], [2300, 6, ""]],
            "kerf": 3,
            "min_leftover": 300,
        },
        {
            "stocks": [[6000, None, ""]],
            "pieces": [[1200, 10, ""], [850, 25, ""], [430, 40, ""], [2300, 6, ""]],
            "kerf": 3,
            "min_leftover": 0,
        },
        {
            "stocks": [[6000, None, "6m"], [3000, None, "3m"]],
            "pieces": [[2900, 3, ""], [1450, 7, ""], [700, 9, ""]],
            "kerf": 2,
            "min_leftover": 500,
        },
        {
            "stocks": [[1500, 2, ""], [1800, 1, ""], [6000, None, ""]],
            "pieces": [[1400, 3, ""], [900, 4, ""]],
            "kerf": 4,
            "min_leftover": 200,
        },
        {
            "stocks": [[2400, None, ""]],
            "pieces": [[600, 8, ""], [590, 4, ""], [310, 9, ""]],
            "kerf": 3,
            "min_leftover": 250,
        },
    ]
    cases = []
    for scenario in scenarios:
        stocks = [Stock(length, qty, label) for length, qty, label in scenario["stocks"]]  # type: ignore[attr-defined]
        pieces = [Piece(length, qty, label) for length, qty, label in scenario["pieces"]]  # type: ignore[attr-defined]
        started = time.perf_counter()
        plan = plan_cuts(stocks, pieces, int(scenario["kerf"]), int(scenario["min_leftover"]))  # type: ignore[call-overload]
        if time.perf_counter() - started > PLAN_CUTS_MAX_S:
            raise RuntimeError("plan_cuts case too slow to be reproducible under its 1 s budget")
        cases.append({**scenario, "plan": plan.to_dict()})
    return cases


def main() -> None:
    fixtures = {
        "note": "Generated by web/scripts/parity_fixtures.py from the Python library. Do not edit.",
        "rng": rng_cases(),
        "best_fill": best_fill_cases(),
        "solvers": solver_cases(),
        "plans": plan_cases(),
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(fixtures, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
