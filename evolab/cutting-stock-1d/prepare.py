"""Deterministic instance generator.

Families:
  shop      orders like a metalwork/frame shop: few piece types, many repeats, 6 m bars, 3 mm kerf
  uniform   many distinct pieces, uniformly sized (classic Falkenauer-style), no kerf
  large     pieces between 1/4 and 3/5 of the bar: hard to pair well
  triplets  (holdout only) pieces built in triples that fill a bar exactly; optimum = n/3.
            Greedy heuristics typically miss it. Measures generalization.
"""

from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path

L = 6000


def shop(seed: int) -> dict:
    rng = random.Random(seed)
    types = rng.randint(8, 25)
    lengths = rng.sample(range(200, 2600, 5), types)
    items = [[w, rng.choice([1, 2, 4, 6, 8, 10, 12, 20, 30, 40])] for w in lengths]
    return {"L": L, "kerf": 3, "items": items}


def uniform(seed: int) -> dict:
    rng = random.Random(seed)
    c = Counter(rng.randint(300, 3000) for _ in range(rng.randint(120, 250)))
    return {"L": L, "kerf": 0, "items": sorted([[w, q] for w, q in c.items()], reverse=True)}


def large(seed: int) -> dict:
    rng = random.Random(seed)
    c = Counter(rng.randint(1500, 3600) for _ in range(rng.randint(80, 160)))
    return {"L": L, "kerf": 2, "items": sorted([[w, q] for w, q in c.items()], reverse=True)}


def triplets(seed: int) -> dict:
    rng = random.Random(seed)
    c: Counter = Counter()
    n = rng.choice([60, 90, 120])
    for _ in range(n // 3):
        while True:
            a = rng.randint(1500, 2999)
            b = rng.randint(1500, 2999)
            cc = L - a - b
            if 1500 <= cc <= 2999:
                break
        c.update([a, b, cc])
    return {"L": L, "kerf": 0, "items": sorted([[w, q] for w, q in c.items()], reverse=True), "optimum": n // 3}


def prepare(data_dir: Path) -> None:
    splits = {
        "dev": [("shop", s) for s in (1, 2, 3, 4)] + [("uniform", s) for s in (5, 6, 7)] + [("large", s) for s in (8, 9, 10)],
        "holdout": [("shop", s) for s in (101, 102)] + [("uniform", s) for s in (103, 104)]
                   + [("large", s) for s in (105, 106)] + [("triplets", s) for s in (107, 108, 109)],
    }
    gens = {"shop": shop, "uniform": uniform, "large": large, "triplets": triplets}
    for split, specs in splits.items():
        d = Path(data_dir) / split
        d.mkdir(parents=True, exist_ok=True)
        for fam, seed in specs:
            (d / f"{fam}-{seed}.json").write_text(json.dumps(gens[fam](seed)), encoding="utf-8")
